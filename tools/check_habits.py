#!/usr/bin/env python3
"""List what a person would not normally leave as it is, in one simulated log (agreed 2026-12-24).

usage: python3 tools/check_habits.py <phone_log.jsonl> [--profile profiles/ID.json] [--json out.json]

check_order.py finds impossible orders; this finds habits that are missing. The same limits hold for every device, so a new
device needs nothing here but a line in ON. A line in the report is a question, not an error: look at it, then fix the
engine or the profile, or accept it. Repeated things come first because a daily oddity can be mined as a false rule.
  NIGHT   noon to noon without a sleep of 2 hours or more
  OUT     an outing longer than OUT_H hours
  LONG    a device on without a break for more than LONG_H hours
  AWAY    a device on during outings of AWAY_MIN minutes or more: share of the outings
  ASLEEP  a device on while the person sleeps: share of the sleeps in which it was on for at least half
  SEASON  heating on in June-September, cooling on in November-March
  NEVER   a controllable device of this home without one command by the person in the whole log
  BEAR    awake at home in a room that is cold / hot / dry / dusty / dark while the device that would help is off
  FLAP    switched off and on again within FLAP_MIN minutes
  CLOCK   one kind of command given in the same minute of the day again and again
All limits are our own [assume]. Only what the log shows: windows without a sensor and devices that were never touched are
not seen as on. The room is the one whose occupancy sensor changed to present last.
"""
import argparse, collections, datetime as dt, json, os

LONG_H, AWAY_MIN, FLAP_MIN = 24, 30, 5
OUT_H = 18          # OUT: an outing longer than this (hours)
SHARE = 0.10        # AWAY, ASLEEP: reported from this share of outings / sleeps
CLOCK_N, CLOCK_SHARE = 20, 0.20  # CLOCK: at least so many times, and this share of that command, in one minute of the day
BEAR_H = 50         # BEAR: hours a year
COLD, HOT, DRY, DUSTY, DARK = 18, 30, 30, 35, 30  # C, C, %RH, ug/m3, lux; 30: the sensor's report step (5 until 2026-12-26: a
# dusk that ended at a last report of 5-30 lux was not counted as dark)
ON = {"switch": lambda v: v == "on", "thermostatMode": lambda v: v in ("heat", "cool"), "contact": lambda v: v == "open",
      "mode": lambda v: v != "off", "percent": lambda v: bool(v), "machineState": lambda v: v in ("run", "pause"),
      "lock": lambda v: v == "unlocked", "operatingState": lambda v: v not in ("docked", "charging", "stopped")}
K = dt.timezone(dt.timedelta(hours=9))
HERE = os.path.dirname(os.path.abspath(__file__))
H = 3600000


def when(ms):
    return dt.datetime.fromtimestamp(ms / 1000, K)


def overlap(spans, a, b):
    return sum(max(0, min(b, y) - max(a, x)) for x, y in spans if x < b and y > a)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("log")
    ap.add_argument("--profile")
    ap.add_argument("--json")
    o = ap.parse_args()
    spec = [json.loads(l) for l in open(os.path.join(HERE, "..", "smarthome_sim", "data", "device_spec.jsonl"), encoding="utf-8")]
    controllable = {d["device"] for d in spec if any(c["commands"] for c in d["capabilities"])}
    sleeps, lines = [], []
    for l in open(o.log, encoding="utf-8"):
        e = json.loads(l)
        p = e.get("payload") or {}
        if e["type"] == "HEALTH" and e["source"] == "SLEEP":
            sleeps.append((p["startTime"], p["endTime"]))
        elif e["type"] == "CONNECTIVITY" and p.get("ssid") == "Home-WiFi":
            lines.append((e["timestamp"], "wifi", None, p.get("state") == "CONNECTED", None))
        elif e["type"] == "SMARTTHINGS" and p.get("change") and p.get("deviceId"):
            c = p["change"]
            lines.append((e["timestamp"], p["deviceId"], c["attribute"], c["value"], (p.get("actor") or {}).get("kind")))
    t0, t1 = lines[0][0], lines[-1][0]
    days = max(1, (t1 - t0) / (24 * H))
    edges = sorted({x for s in sleeps for x in s})
    spans, start, flap, last_off = collections.defaultdict(list), {}, collections.Counter(), {}
    clock, by_cmd, used = collections.Counter(), collections.Counter(), set()
    aways, away_since, home = [], None, True
    val, room, bear, bear_days, awake_h = {}, None, collections.Counter(), collections.defaultdict(set), 0
    prev, si, ei = t0, 0, 0
    sleeps.sort()

    def need(r):
        """what is wrong in room r now and what would help: (name, is a helper on?)"""
        g = lambda dev, a, rr=r: val.get((f"{rr}.{dev}", a))
        lamp = any(g(d, "switch") == "on" for d in ("light", "lamp", "tv")) or (r == "dining_room" and g("light", "switch", "kitchen") == "on")
        near = {"dining_room": "kitchen", "hallway": "living_room"}.get(r, r)
        heat, cool = g("floor_heating", "thermostatMode", near) == "heat", g("heating_cooling_unit", "switch", near) == "on"
        T, RH, PM, LX = g("temperature_sensor", "temperature"), g("humidity_sensor", "humidity"), g("air_quality_sensor", "fineDustLevel"), g("light_sensor", "illuminance")
        out = []
        if T is not None and T < COLD and r not in ("balcony", "utility_room"): out.append(("cold", heat))
        if T is not None and T >= HOT and r not in ("balcony", "utility_room"): out.append(("hot", cool or g("window_contact", "contact") == "open"))
        if RH is not None and RH < DRY and r.startswith("room"): out.append(("dry", g("humidifier", "switch") == "on"))
        if PM is not None and PM >= DUSTY and r == "living_room": out.append(("dusty", bool(g("air_purifier", "percent"))))
        if LX is not None and LX < DARK: out.append(("dark", lamp))
        return out

    for t, d, a, v, who in lines:
        while prev < t:  # the time since the last line, cut at sleep edges
            while ei < len(edges) and edges[ei] <= prev: ei += 1
            n = min(t, edges[ei]) if ei < len(edges) else t
            while si < len(sleeps) and sleeps[si][1] <= prev: si += 1
            if home and room and not (si < len(sleeps) and sleeps[si][0] <= prev):
                awake_h += (n - prev) / H
                for name, helped in need(room):
                    if not helped:
                        bear[name, room] += (n - prev) / H
                        bear_days[name, room].add(when(prev).date())
            prev = n
        if d == "wifi":
            if not v and home: away_since = t
            if v and not home and away_since: aways.append((away_since, t))
            home = v
            continue
        val[d, a] = v
        if a == "presence" and v == "present": room = d.split(".")[0]
        kind = d.split(".")[1]
        if who == "user":
            used.add(kind)
            if a in ON:
                m = when(t)
                clock[kind, a, str(v), m.hour * 60 + m.minute] += 1
                by_cmd[kind, a, str(v)] += 1
        if a in ON and kind in controllable | {"window_contact", "door_contact"}:
            on = ON[a](v)
            if on and (d, a) not in start:
                start[d, a] = t
                if t - last_off.get((d, a), -1e18) <= FLAP_MIN * 60000: flap[d] += 1
            elif not on and (d, a) in start:
                spans[d, a].append((start.pop((d, a)), t))
                last_off[d, a] = t
    for k, s in start.items():
        spans[k].append((s, t1))

    F = []  # (rule, times a year, text)
    outs = [x for x in aways if x[1] - x[0] >= AWAY_MIN * 60000]
    for (d, a), sp in spans.items():
        long = [x for x in sp if x[1] - x[0] > LONG_H * H]
        if long:
            m = max(long, key=lambda x: x[1] - x[0])
            F.append(("LONG", len(long), f"{d} on for more than {LONG_H} h {len(long)} times, longest {(m[1]-m[0])/H:.0f} h from {when(m[0]):%m-%d %H:%M}"))
        n = [overlap(sp, *x) / H for x in outs if overlap(sp, *x) >= (x[1] - x[0]) / 2]
        if outs and len(n) >= SHARE * len(outs):
            F.append(("AWAY", len(n), f"{d} on in {len(n)} of {len(outs)} outings ({len(n)/len(outs):.0%}), {sum(n):.0f} h"))
        n = [overlap(sp, *x) / H for x in sleeps if overlap(sp, *x) >= (x[1] - x[0]) / 2]
        if sleeps and len(n) >= SHARE * len(sleeps):
            F.append(("ASLEEP", len(n), f"{d} on in {len(n)} of {len(sleeps)} sleeps ({len(n)/len(sleeps):.0%})"))
        cool = d.endswith("heating_cooling_unit")
        if a == "thermostatMode" or (cool and a == "switch"):
            off = [(x, y) for x, y in sp if when(x).month in ((11, 12, 1, 2, 3) if cool else (6, 7, 8, 9))]
            if off: F.append(("SEASON", len(off), f"{d} {'cooling in winter' if cool else 'heating in summer'} {len(off)} times, {sum(y-x for x, y in off)/H:.0f} h"))
    notes = json.dumps(json.load(open(o.profile, encoding="utf-8")).get("notes"), ensure_ascii=False) if o.profile else ""
    own = notes.split("Optional appliances owned:")[1].split(".")[0] if "Optional appliances owned:" in notes else None
    for k in sorted(controllable - used):
        w = "" if not o.profile else " (owned, by the profile)" if own and k.replace("_", " ") in own.replace("_", " ") else " (not owned, by the profile)" if own else " (the profile does not say which optional appliances are owned)"
        F.append(("NEVER", 0, f"{k}: no command all through the log{w}"))
    # nights and outings (2026-12-28): noon to noon without a sleep of 2 h or more; out for longer than OUT_H
    slept = {when(a - 12 * H).date() for a, b in sleeps if b - a >= 2 * H}
    first, last = when(t0).date(), when(t1 - 24 * H).date()
    awake = [first + dt.timedelta(days=k) for k in range((last - first).days + 1) if first + dt.timedelta(days=k) not in slept]
    if awake: F.append(("NIGHT", len(awake), f"{len(awake)} nights without sleep, e.g. {awake[0]:%m-%d}"))
    far = [x for x in aways if x[1] - x[0] > OUT_H * H]
    if far:
        m = max(far, key=lambda x: x[1] - x[0])
        F.append(("OUT", len(far), f"out for more than {OUT_H} h {len(far)} times, longest {(m[1]-m[0])/H:.0f} h from {when(m[0]):%m-%d %H:%M}"))
    helper = dict(cold="heating off", hot="cooling off, window closed", dry="no humidifier on", dusty="purifier off", dark="no light, lamp or TV on")
    for (name, r), h in bear.items():
        if h >= BEAR_H * days / 365:
            F.append(("BEAR", len(bear_days[name, r]), f"{name} in {r}, {helper[name]}: {h:.0f} h awake on {len(bear_days[name, r])} days"))
    for d, n in flap.items():
        if n >= 12 * days / 365: F.append(("FLAP", n, f"{d} off and on again within {FLAP_MIN} min {n} times"))
    for (k, a, v, m), n in clock.items():
        tot = by_cmd[k, a, v]
        if n >= CLOCK_N and n >= CLOCK_SHARE * tot:
            F.append(("CLOCK", n, f"{k}.{a}={v} at {m//60:02d}:{m%60:02d} {n} of {tot} times ({n/tot:.0%})"))
    order = ["NIGHT", "OUT", "LONG", "AWAY", "ASLEEP", "SEASON", "NEVER", "BEAR", "FLAP", "CLOCK"]
    F.sort(key=lambda f: (order.index(f[0]), -f[1]))
    print(f"{o.log}: {days:.0f} days, {len(outs)} outings, {len(sleeps)} sleeps, awake at home {awake_h:.0f} h, {len(F)} to look at")
    for r, _, text in F: print(f"  {r:7s}{text}")
    if o.json: json.dump([dict(rule=r, times=n, text=x) for r, n, x in F], open(o.json, "w"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
