#!/usr/bin/env python3
"""Check an agent profile (profiles/<personaId>.json) before running it.

usage: python3 check_profile.py profiles/063.json
Checks: agent_profile.schema.json (with pattern.schema.json for trigger / condition / action),
every name against vocabulary.json (same checks as validate_patterns.py, each {"choice": [...]} option checked),
and each kind 'pattern' behaviour's embedded structured pattern with validate_patterns.py's checks.
Exit code 1 if any ERROR.
"""
import datetime
import json, sys, os, copy, itertools
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
from validate_patterns import Checker


def expand(obj):
    """all variants of obj with every {"choice": [...]} replaced by one option"""
    if isinstance(obj, dict):
        if "choice" in obj and set(obj) <= {"choice", "weights"}:
            return [x for opt in obj["choice"] for x in expand(opt)]
        keys = list(obj)
        out = []
        for combo in itertools.product(*[expand(obj[k]) for k in keys]):
            out.append(dict(zip(keys, combo)))
        return out
    if isinstance(obj, list):
        return [list(c) for c in itertools.product(*[expand(x) for x in obj])] if obj else [[]]
    return [obj]


KEEP_ON_TYPES = {"window_contact", "heating_cooling_unit", "floor_heating", "tv", "air_purifier", "humidifier"}  # as PLAN_MIN in agent.py


def keep_on_type(a):
    dev = (a.get("args") or {}).get("device")
    if a.get("do") not in ("home.command", "home.record") or not isinstance(dev, str):
        return False
    t = dev.rsplit(".", 1)[-1]
    return t in KEEP_ON_TYPES


def switches_on(a):
    args = a.get("args") or {}
    if a["do"] == "home.record":
        return args.get("value") == "open"
    cmd, xs = args.get("command"), args.get("args") or []
    first = xs[0] if xs else None
    if isinstance(first, dict) and "choice" in first:
        return True  # some options switch on
    return (cmd in ("on", "open") or (cmd == "setThermostatMode" and first in ("cool", "heat"))
            or (cmd == "setPercent" and isinstance(first, (int, float)) and first > 0))


DAY_NAMES = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]
LONG_WALK_MIN = 60  # one way; an assumption, only a warning
TRIP_SLACK_MIN = 10  # a departure can start a little after its drawn minute


def day_set(days):
    if days in (None, "all"):
        return set(DAY_NAMES)
    return set(DAY_NAMES[:5]) if days == "weekdays" else set(DAY_NAMES[5:]) if days == "weekends" else set(days)


def minutes(hhmm):
    h, m = hhmm.split(":")
    return int(h) * 60 + int(m)


def options(x):
    return x["choice"] if isinstance(x, dict) and "choice" in x else [x]


def places_of(b):
    """the places a rule's place condition allows; None = no such condition"""
    for c in b.get("conditions") or []:
        if c["kind"] == "place" and c.get("op") in ("is", "in"):
            return c["place"] if isinstance(c["place"], list) else [c["place"]]
    return None


SAME_FOR_ALL = ("airport", "station", "stadium")  # one real place each


def check_trips(prof):
    """does the person always get home again, and to bed? (2026-12-28: test_retiree walked 132 min to the market, came there after the
    drawn minute of the way home, and stood there until the next day, 34 times a year)"""
    from smarthome_sim.phone import PLACES as SHARED, TRAVEL_MODES, ROAD_FACTOR, km_between
    out, beh = [], prof["behaviours"]
    own = (prof.get("places") or {}).get("at")
    PLACES = {k: dict(v, lat=own[k][0], lng=own[k][1]) if own and k in own else v for k, v in SHARED.items()}
    if not own:
        out.append(("WARN", "-", "no places: home and every place at the coordinates shared by all; run pipeline/sample_places.py"))

    def ride(frm, to, mode):
        M, a, b = TRAVEL_MODES.get(mode), PLACES.get(frm), PLACES.get(to)
        if not M or not a or not b or a.get("lat") is None or b.get("lat") is None:
            return 0
        return km_between(a, b) * ROAD_FACTOR / M["kmh"] * 60 + sum(x[1] for x in M["before"]) + sum(x[1] for x in M["after"])

    travels = [(b, [a for a in b["actions"] if a["do"] == "person.travel"]) for b in beh]
    travels = [(b, t) for b, t in travels if t]

    def ways_on(place):
        for b, t in travels:
            at = places_of(b)
            ev = b["trigger"].get("event") or {}
            if at is None and ev.get("what") == "arrive" and ev.get("place"):
                at = [ev["place"]]
            if at is not None and place in at and b.get("probability", 1) == 1 and any(to != place for to in options(t[0]["args"]["to"])):
                yield b

    for b, t in travels:
        for to in {x for a in t for x in options(a["args"]["to"])} if own else ():
            if to not in own and to not in SAME_FOR_ALL:
                out.append(("ERROR", b["id"], f"{to} has no place of the person's own (no data): use another kind of place"))
        last = t[-1]["args"]  # a rule that travels on by itself (there and back) counts from its last trip
        if len(t) > 1 and options(last["to"]) == ["home"]:
            continue
        tr = b["trigger"]
        for to in options(last["to"]):
            if to == "home":
                continue
            starts = [p for p in (places_of(b) or ["home"]) if p != to]
            trip = max([ride(p, to, m) for p in starts for m in options(last["mode"])] or [0])
            walk = max([ride(p, to, "walk") for p in starts] or [0]) if "walk" in options(last["mode"]) else 0
            if walk > LONG_WALK_MIN:
                out.append(("WARN", b["id"], f"walks {walk:.0f} min one way to {to}"))
            late = None  # latest arrival, minutes after 0:00 of the day the rule runs
            if tr.get("window"):
                a, z = minutes(tr["window"]["from"]), minutes(tr["window"]["to"])
                late = z + (1440 if z < a else 0) + trip + TRIP_SLACK_MIN
            ways = list(ways_on(to))
            if not ways:
                out.append(("ERROR", b["id"], f"no rule (probability 1) takes the person away from {to} again"))
                continue
            days, ok = day_set(tr.get("days")), set()
            for w in ways:
                wt = w["trigger"]
                if wt["kind"] == "event":
                    if (wt.get("event") or {}).get("what") == "arrive" and (wt["event"].get("place") in (None, to)):
                        ok |= set(DAY_NAMES)
                elif wt.get("window") and late is not None and not wt.get("months"):
                    a, z = minutes(wt["window"]["from"]), minutes(wt["window"]["to"])
                    if (late <= a if wt["kind"] == "daily" else late <= z + (1440 if z < a else 0)):
                        ok |= day_set(wt.get("days"))
            miss = [d for d in DAY_NAMES if d in days - ok]
            if miss:
                when = f"{int(late // 60):02d}:{int(late % 60):02d}" if late is not None else "any time"
                out.append(("ERROR", b["id"], f"can reach {to} as late as {when} ({', '.join(miss)}), after the way home ({', '.join(w['id'] for w in ways)}) was due: "
                                              "the person would stay there until the next day. Start the way home from the arrival (event arrive, delayMinutes = the stay)"))
    beds = [b for b in beh if any(a["do"] == "phone.sleep" for a in b["actions"])]
    if not beds:
        out.append(("ERROR", "-", "no rule puts the person to bed (phone.sleep)"))
    elif travels:
        late_beds = [b for b in beds if (b["trigger"].get("event") or {}).get("what") == "arrive" and b["trigger"]["event"].get("place") == "home"]
        if not late_beds:
            out.append(("ERROR", "-", "no rule to go to bed after coming home later than bedtime (event arrive home -> phone.sleep): such a night has no sleep"))
        for b in beds:
            w = b["trigger"].get("window")
            if b in late_beds or not w or not late_beds or minutes(w["from"]) < 12 * 60:
                continue
            for l in late_beds:
                lw = next((c["window"] for c in l.get("conditions") or [] if c["kind"] == "time" and "window" in c), None)
                d = l["trigger"].get("delayMinutes") or 0
                d = d.get("min", 0) if isinstance(d, dict) else d
                if lw and minutes(lw["from"]) >= 12 * 60 and minutes(lw["from"]) - d > minutes(w["from"]):
                    out.append(("ERROR", l["id"], f"starts at {lw['from']}, but {b['id']} can be due from {w['from']}: coming home in between leaves a night without sleep"))
    return out


def check_calendar(prof):
    """can every calendar condition find an event, and do the profile's own entries make sense?"""
    out, own = [], prof.get("calendar") or []
    from smarthome_sim.holidays import BY_YEAR
    a = datetime.date.fromisoformat(prof["simulation"]["startDate"])
    for y in {a.year, (a + datetime.timedelta(days=prof["simulation"]["days"] - 1)).year} - set(BY_YEAR):
        out.append(("ERROR", "simulation", f"no public holidays listed for {y}: add them to smarthome_sim/holidays.py"))
    adds = [a["args"] for b in prof["behaviours"] for a in b["actions"] if a["do"] == "phone.calendarAdd"]
    titles = [x["title"] for x in own] + [str(t) for a in adds for t in options(a.get("title", ""))]
    for x in own:
        if x.get("arrives") and x["arrives"][:10] < prof["simulation"]["startDate"]:
            out.append(("ERROR", x["title"], "arrives before the log begins: leave arrives out"))
        if x.get("arrives") and x["arrives"] >= (x.get("date") or x.get("from") or "9999") + "T" + x["start"]:
            out.append(("ERROR", x["title"], "arrives after it has begun"))
    for b in prof["behaviours"]:
        for c in b.get("conditions") or []:
            if c["kind"] == "calendar":
                w = c.get("titleContains") or ""
                if not any(str(k).lower() in t.lower() for k in (w if isinstance(w, list) else [w]) for t in titles):
                    out.append(("ERROR", b["id"], f"no event with {w!r} in the title: neither in `calendar` nor added by a rule"))
    return out


def main():
    path = sys.argv[1]
    prof = json.load(open(path, encoding="utf-8"))
    vocab = json.load(open(os.path.join(HERE, "vocabulary.json"), encoding="utf-8"))
    out = []
    try:
        import jsonschema
        from referencing import Registry, Resource
        ps = json.load(open(os.path.join(HERE, "pattern.schema.json")))
        prs = json.load(open(os.path.join(HERE, "agent_profile.schema.json")))
        reg = Registry().with_resource("pattern.schema.json", Resource.from_contents(ps))
        # choice objects are not in pattern.schema.json: validate the schema on one expansion per behaviour
        flat = copy.deepcopy(prof)
        flat["behaviours"] = [expand(b)[0] for b in prof["behaviours"]]
        for e in jsonschema.Draft202012Validator(prs, registry=reg).iter_errors(flat):
            out.append(("ERROR", "schema", f"{'/'.join(map(str, e.absolute_path)) or '(top)'}: {e.message[:200]}"))
        for b in prof["behaviours"]:
            if b["kind"] == "pattern" and "pattern" in b:
                for e in jsonschema.Draft202012Validator(ps).iter_errors(b["pattern"]):
                    out.append(("ERROR", b["id"], f"pattern schema: {'/'.join(map(str, e.absolute_path))}: {e.message[:200]}"))
    except ImportError:
        out.append(("WARN", "-", "jsonschema / referencing not installed; schema part skipped"))
    chk = Checker(vocab)
    if prof["houseType"] not in vocab["houseTypes"]:
        out.append(("ERROR", "-", f"houseType {prof['houseType']} unknown"))
    elif prof["variant"] not in vocab["houseTypes"][prof["houseType"]]["variants"]:
        out.append(("ERROR", "-", f"variant {prof['variant']} not in {vocab['houseTypes'][prof['houseType']]['variants']}"))
    REAL_BALCONY = {"3room-A", "3room-B", "4room-A", "4room-B", "4room-C"}  # room_profiles.json: balcony with glassM2
    if prof.get("variant") not in REAL_BALCONY and "balcony" in json.dumps(prof["behaviours"]):
        # agreed 2026-11-25: plans under 84 m2 are expanded and have no balcony at all (no room, devices or way to it)
        out.append(("ERROR", "-", f"the behaviours use the balcony but {prof.get('variant')} has none (only 3room-A/B, 4room-A/B/C)"))
    for k in ("homeBaseRanges", "homeBaseHabits", "idleActivityRanges", "idleActivityHabits"):
        if prof.get("variant") not in REAL_BALCONY and "balcony" in json.dumps(prof.get(k)):
            out.append(("WARN", k, f"names the balcony, which {prof.get('variant')} does not have (the engine skips it)"))
    if prof["start"]["place"] not in vocab["places"]:
        out.append(("ERROR", "start", f"unknown place {prof['start']['place']}"))
    ids = [b["id"] for b in prof["behaviours"]]
    for d in {i for i in ids if ids.count(i) > 1}:
        out.append(("ERROR", d, "duplicate behaviour id"))
    for b in prof["behaviours"]:
        for var in expand({k: b[k] for k in ("trigger", "conditions", "actions")}):
            p = {"patternId": b["id"], "houseType": prof["houseType"], "roomRoles": prof["roomRoles"], "patternType": "temporal_numeric",
                 "trigger": var["trigger"], "conditions": var["conditions"], "actions": var["actions"], "shift": None,
                 "prerequisites": [{"kind": "calendar", "spec": {"title": str(w)}} for c in var["conditions"] if c["kind"] == "calendar"  # titles: check_calendar
                                   for w in ([c.get("titleContains") or ""] if not isinstance(c.get("titleContains"), list) else c["titleContains"][:1])]}
            chk.pattern(p)
        if b["kind"] == "pattern" and "pattern" in b:
            chk.pattern(b["pattern"])
        if b["kind"] != "pattern" and "floor_heating" in json.dumps(b["actions"]) and prof.get("heatingHabits"):
            out.append(("WARN", b["id"], "a routine operates floor_heating although the engine heats from heatingHabits"))
        # a switch-on right before leaving / sleep in the same rule is skipped and switched off by the engine unless keepOn
        acts = b["actions"]
        ev = (b["trigger"].get("event") or {}) if b["trigger"]["kind"] == "event" else {}
        starts_at_leave = ev.get("source") == "person" and ev.get("what") in ("depart", "fall_asleep")
        for i, a in enumerate(acts):
            if (a.get("revert") or {}).get("byDevice"):
                dev = str((a.get("args") or {}).get("device", "")).rsplit(".", 1)[-1]
                if not vocab["deviceTypes"].get(dev, {}).get("reserveOff"):
                    out.append(("ERROR", b["id"], f"actions[{i}] revert byDevice: {dev} cannot switch itself off after a time; "
                                                  "let the person switch it off (drop byDevice)"))
            if a.get("keepOn") or not keep_on_type(a) or not switches_on(a):
                continue
            later = any(x["do"] in ("person.travel", "phone.sleep") for x in acts[i + 1:])
            if later or starts_at_leave:
                out.append(("WARN", b["id"], f"actions[{i}] switches on {a['args']['device']} right before leaving or sleep: "
                                             "add \"keepOn\": true if it is meant to stay on, else the engine skips it"))
    out += check_trips(prof)
    out += check_calendar(prof)
    ws = prof.get("windowSensors")
    if ws is None:
        out.append(("WARN", "-", "no windowSensors: every window gets a sensor (choose the rooms for the persona)"))
    else:
        for b in prof["behaviours"]:
            if b["kind"] != "pattern":
                continue
            for r in ("living_room", "room1", "room2", "room3", "room4", "kitchen", "utility_room", "balcony"):
                if f"{r}.window_contact" in json.dumps(b) and r not in ws["rooms"]:
                    out.append(("ERROR", b["id"], f"pattern uses {r}.window_contact but windowSensors has no {r}: that window writes no line"))
        plans = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "smarthome_sim", "data", "room_profiles.json")))
        rooms = plans.get(prof.get("variant"), {}).get("rooms", {})
        for r in ws["rooms"]:
            if r != "balcony" and rooms and not rooms.get(r, {}).get("window"):
                out.append(("ERROR", "-", f"windowSensors has {r} but {prof.get('variant')} has no outer window there"))
        if "balcony" in ws["rooms"] and prof.get("variant") not in REAL_BALCONY:
            out.append(("ERROR", "-", f"windowSensors has balcony but {prof.get('variant')} has no real balcony"))
    ch = prof.get("curtainHabits")
    if ch is None:
        out.append(("WARN", "-", "no curtainHabits: bedroom curtains stay as they start (open)"))
    elif ch.get("balconyGlass") and prof.get("variant") not in REAL_BALCONY:
        out.append(("ERROR", "-", f"curtainHabits.balconyGlass but {prof.get('variant')} has no real balcony"))
    if "heatingRanges" in prof and "heatingHabits" not in prof:
        out.append(("WARN", "-", "heatingRanges without heatingHabits: run pipeline/sample_heating_person.py"))
    if "idleActivityRanges" in prof and "idleActivityHabits" not in prof:
        out.append(("WARN", "-", "idleActivityRanges without idleActivityHabits: run pipeline/sample_idle_person.py"))
    if "homeBaseRanges" in prof and "homeBaseHabits" not in prof:
        out.append(("WARN", "-", "homeBaseRanges without homeBaseHabits: run pipeline/sample_home_base_person.py"))
    if "dryingRanges" in prof and "dryingHabits" not in prof:
        out.append(("WARN", "-", "dryingRanges without dryingHabits: run pipeline/sample_drying_person.py"))
    if "laundryRanges" in prof and "laundryHabits" not in prof:
        out.append(("WARN", "-", "laundryRanges without laundryHabits: run pipeline/sample_laundry_person.py"))
    if "showerRanges" in prof and "showerHabits" not in prof:
        out.append(("WARN", "-", "showerRanges without showerHabits: run pipeline/sample_shower_person.py"))
    if "hoodRanges" in prof and "hoodHabits" not in prof:
        out.append(("WARN", "-", "hoodRanges without hoodHabits: run pipeline/sample_hood_person.py"))
    if "coolingRanges" in prof and "coolingHabits" not in prof:
        out.append(("WARN", "-", "coolingRanges without coolingHabits: run pipeline/sample_cooling_person.py"))
    if "windowRanges" in prof and "windowHabits" not in prof:
        out.append(("WARN", "-", "windowRanges without windowHabits: run pipeline/sample_window_person.py"))
    if "phone" not in prof:
        out.append(("WARN", "-", "no phone: the person gets a Galaxy S24; run pipeline/sample_phone.py"))
    if "building" not in prof:
        out.append(("WARN", "-", "no building: the flat gets the 2018 insulation standard; run pipeline/sample_building.py"))
    elif prof["building"]["completedYear"] < 2009 and (prof.get("ventilationHabits") or {}).get("uses"):
        out.append(("ERROR", "-", "ventilationHabits.uses in a building completed before 2009: run pipeline/sample_ventilation_person.py again"))
    if "ventilationRanges" in prof and "ventilationHabits" not in prof:
        out.append(("WARN", "-", "ventilationRanges without ventilationHabits: run pipeline/sample_ventilation_person.py"))
    seen = set()
    for x in chk.out + out:
        if x in seen: continue
        seen.add(x); print(f"{x[0]} {x[1]}: {x[2]}")
    n_err = sum(1 for x in seen if x[0] == "ERROR")
    print(f"{len(prof['behaviours'])} behaviour(s) ({sum(b['kind'] == 'pattern' for b in prof['behaviours'])} pattern), {n_err} error(s), {sum(1 for x in seen if x[0] == 'WARN')} warning(s)")
    sys.exit(1 if n_err else 0)


if __name__ == "__main__":
    main()
