"""The smart home: devices, sensor reports, the log saving policy and the person's front door / presence.
Ported from smarthome-sim.html (class Simulator). Times are epoch ms (Korea time)."""
import bisect
import math
import random

from .timeutil import DAY_MS, MIN_MS, iso_local, start_of_day, js_round
from .weather import outdoor_at
from .house import (House, Neighbours, SPEC, ROOM_PROFILES, DEFAULT_VARIANT, PHYS, SENSOR_ATTRS, round_to, vapor_from_rh, OP_STATE, CYCLE_MINUTES, unit_on)
from .phone import Phone
from .schedules import Schedules

# background lines (2026-12-02: 0, was 500 from the browser simulator): N lines a day spread over the sensors, each
# repeating the sensor's last value even when it did not change (reason "background"). Neither the reconstructed format
# (pipeline/event-formats-v3.json: sensor reason "initial" only) nor SmartThings' history (unchanged values are not stored
# unless the driver forces state_change) has them; kept as a setting.
DEFAULT_BACKGROUND_PER_DAY = 0
# which sensor reports the stored log keeps (2026-12-02): "device" = reports whose value moved at least the sensor's
# threshold (PHYS["report"][type]["th"]) from the last stored one, any change for sensors without one (none since the noise
# sensor was removed, 2026-12-17); "thinned" = the earlier choice: reports right after an action
# in that room (action_window, even unchanged) and big changes (BIG_CHANGE) only
LOG_POLICY = "device"
# minutes [before, after] an action whose room's sensor reports are all kept
ACTION_WINDOWS = dict(light=[5, 10], lamp=[5, 10], curtain=[5, 10], tv=[5, 30], air_purifier=[5, 30],
                      heating_cooling_unit=[10, 60], humidifier=[10, 60], window_contact=[10, 60], door_contact=[10, 60],
                      stove=[10, 60], oven=[10, 60], occupancy_sensor=[10, 60], washer=[5, 30], dryer=[5, 30], dishwasher=[5, 30],
                      robot_vacuum=[5, 30])
DEFAULT_WINDOW = [5, 10]
MAX_AFTER_MIN = 60
# a "big change" versus the last saved value
BIG_CHANGE = dict(
    pm25=dict(bounds=[15, 35, 75], hys=2),                 # PM2.5 forecast grades
    co2=dict(bounds=[1000], hys=50, delta=300),            # 1,000 ppm indoor standard
    humidity=dict(bounds=[40, 60], hys=2, delta=10),       # 40-60% recommended range
    temperature=dict(bounds=[18, 26], hys=0.5, delta=2),   # simulator's choice
    illuminance=dict(bounds=[50], hys=10, rel=0.5, relFloor=50),
)
HAND_RECORDED = ("window_contact", "door_contact")
# front door: unlock, open, close, auto-lock (seconds after the start: simulator's choice)
FRONT_DOOR = dict(autoLock=True, openSec=5, closeSec=10, lockSec=12)
# appliances that switch themselves off after this many minutes on. Stove (2026-12-31: an induction hob; before, a gas range, 4 h): Samsung's
# hobs stop after 6 / 5 / 4 / 1.5 h without a touch at level 1-3 / 4-6 / 7-9 / 10-15 (samsungsvc.co.kr/solution/42374). Our hob has no level:
# taken as 10-15, since our cookings are short (median 6-15 min: boiling, frying) [assume], and counted from switching on [assume].
# Oven "automatically turn off the oven after 12 hours during baking functions" (GE range manual)
AUTO_OFF_MIN = dict(stove=90, oven=720)
# An induction hob in Korea cannot be switched on from an app (safety rules; Samsung's hobs with "smart control" can be switched off, zdnet.co.kr
# 2024-03-29). [assume: every home's hob is one of those]
HAND_ONLY = {("stove", "on"): "an induction hob is switched on by hand only"}
# robot vacuum: 1% a minute while cleaning (Samsung's Jet Bot Combo: 70-180 min by setting, 128 measured vacuuming), 300 min from empty to full
# (Samsung 240-300 min by model: VR7MD977xx; 300 for the 2026 one). Before 2026-12-31: 50 min, no source. Battery counted in thirds of a percent
ROBOT_RUN_MIN, ROBOT_CHARGE_MIN = 100, 300
ROBOT_PAUSE_MIN = 20  # a paused robot goes back to its station (Samsung's 2026 Bespoke AI Steam, samsungsvc.co.kr/video/4601395)
ROOM_LABEL_FOR_REFUSAL = None


def big_change(ek, last, v):
    if last is None:
        return "initial"
    c = BIG_CHANGE[ek]
    if "bounds" in c and any((last <= b and v > b + c["hys"]) or (last > b and v < b - c["hys"]) for b in c["bounds"]):
        return "big_change"
    if c.get("delta") is not None and abs(v - last) >= c["delta"]:
        return "big_change"
    if c.get("rel") is not None and abs(v - last) >= c["rel"] * max(abs(last), c.get("relFloor") or 1):
        return "big_change"
    return None


_ORDER = {"_": 1, ".": 2, "|": 3}


def _locale_key(s):
    """the order of JavaScript localeCompare for these ids: punctuation (_ . |) < digits < letters, case ignored first"""
    return ([_ORDER.get(ch, 10 + ord(ch) - 48 if ch.isdigit() else 100 + ord(ch.lower())) for ch in s], s.swapcase())


# off reservations (agreed 2026-12-28): the person sets a running device to switch itself off. The air conditioner keeps it in its list of
# schedules (schedules.py). Purifier, TV and humidifier: no attribute for it in the device records read, so only the switch-off is
# written. TV: sleep timer, set on the TV, up to 180 min (samsungsvc.co.kr/solution/4000967); a day for the others [assume].
# Humidifier (2026-12-29): 1, 4 or 8 h, the timer of Miro humidifiers (an unofficial SmartThings driver for them; LG U+ page).
RESERVE_OFF = dict(heating_cooling_unit=dict(off=("switch", "switch", "off"), maxMin=1440, app=True),
                   air_purifier=dict(off=("fanSpeedPercent", "percent", 0), maxMin=1440, app=True),
                   tv=dict(off=("switch", "switch", "off"), maxMin=180, app=False),
                   humidifier=dict(off=("switch", "switch", "off"), maxMin=480, app=True, only=(60, 240, 480)))


class EventLog:
    """the home log, kept in time order"""

    def __init__(self):
        self.entries, self.times = [], []

    def add(self, e, t=None):
        t = t if t is not None else e["_t"]
        if not self.times or self.times[-1] <= t:
            self.entries.append(e)
            self.times.append(t)
            return
        i = bisect.bisect_right(self.times, t)
        self.entries.insert(i, e)
        self.times.insert(i, t)


class Clock:
    def __init__(self, ms=0):
        self.ms = ms

    def now(self):
        return self.ms

    def set_to(self, ms):
        self.ms = ms


class Simulator:
    def __init__(self, variant=DEFAULT_VARIANT, start_ms=0, seed=0, spec=SPEC, background_per_day=DEFAULT_BACKGROUND_PER_DAY, places=None):
        self.spec = spec
        self.rng = random.Random(seed)
        self.log = EventLog()
        self.clock = Clock(start_ms)
        self.house_id = "house001"
        self.variant = variant
        self.last_step = None
        self.front_door_until = 0  # the person is at the front door (written ahead by use_front_door) until then
        self.not_before = 0  # no line stamped before this (the end of an action that ran on into this minute)
        self.background_per_day = background_per_day
        self.pending = dict(raw=[], actions=[], openDay=None, rangeStart=None)
        self.last_saved, self.last_raw = {}, {}
        self.last_refusal = None
        self.phone = Phone(self, places)
        self.house = House(variant, spec, start_ms)
        self.schedules = Schedules(self)
        self.house.env.neighbours = Neighbours(seed)  # the flats above and below drift with this run's seed
        self.type = ROOM_PROFILES[variant]["houseType"]
        self.sync_router(True)
        devs = list(self.house.devices.values())
        self._auto_off = [d for d in devs if d.type in AUTO_OFF_MIN]
        self._cycle = [d for d in devs if d.type in OP_STATE]
        self.dryer_load = None  # {small, standard, large: weight}: the person's laundry habit (profile dryerLoad); None = standard
        self._robot = [d for d in devs if d.type == "robot_vacuum"]
        self._oven = [d for d in devs if d.type == "oven"]
        self._floor = [d for d in devs if d.type == "floor_heating"]
        self._humidifiers = [d for d in devs if d.type == "humidifier"]
        self._reservable = [d for d in devs if d.type in RESERVE_OFF]
        self._sensors = [(d, cap, attr, ek, f"{d.id}|{cap}.{attr}") for d in devs for cap, attr, ek in SENSOR_ATTRS.get(d.type, ())]
        self._sensor_keys = sorted(self._sensors, key=lambda s: _locale_key(s[4]))

    def gauss(self):
        r = self.rng.random
        u = 0
        while not u:
            u = r()
        v = 0
        while not v:
            v = r()
        return math.sqrt(-2 * math.log(u)) * math.cos(2 * math.pi * v)

    # ----- log lines -----
    def sync_router(self, silent=False, time=None):
        h = self.house
        router = next((d for d in h.devices.values() if d.type == "wifi_router"), None)
        if not router:
            return 0
        smart = sum(1 for d in h.devices.values() if d.sensor) - 1
        ch = router.set("connectedDevices", "connectedDevices", smart + (1 if self.phone.s["wifi"] == self.phone.places["home"]["wifi"] else 0))
        if not ch["changed"] or silent:
            return 0
        self.record(router, ch, "device", None, [], time)
        return 1

    def build(self, device, change, source, command, args, time=None, reason=None, channel=None):
        t = self.clock.now() if time is None else time
        t = max(t, self.not_before)
        return {"time": iso_local(t), "houseId": self.house_id, "houseType": self.type, "houseVariant": self.variant,
                "weather": outdoor_at(t)["weather"], "deviceId": device.id, "roomId": device.roomId, "device": device.type,
                "capability": change["capability"], "attribute": change["attribute"], "value": change["value"],
                "previousValue": change["previousValue"], "source": source, "command": command, "args": args if args is not None else [],
                "channel": (channel or "physical") if source == "command" else None, "reason": reason, "_t": t}

    def record(self, device, change, source, command, args, time=None, channel=None, reason=None):
        e = self.build(device, change, source, command, args, time, reason, channel)
        if not device.sensor:  # a window without a sensor: opened or closed, but nothing reports it
            if source in ("command", "manual", "event"):
                self.note_action(device, time)
            return e
        self.log.add(e)
        self.phone.copy_home([e])
        if source in ("command", "manual", "event"):
            self.note_action(device, time)
        return e

    def note_action(self, device, time=None):
        t = self.clock.now() if time is None else time
        before, after = ACTION_WINDOWS.get(device.type, DEFAULT_WINDOW)
        rooms = [device.roomId]
        self.pending["actions"].append(dict(t=t, frm=t - before * MIN_MS, to=t + after * MIN_MS, rooms=rooms))

    def set_presence(self, room_id, time=None):
        t = self.clock.now() if time is None else time
        sensors = [d for d in self.house.devices.values() if d.type == "occupancy_sensor"]
        sensors.sort(key=lambda d: d.roomId == room_id)  # "not present" lines first
        n = 0
        for d in sensors:
            ch = d.set("presenceSensor", "presence", "present" if d.roomId == room_id else "not present")
            if not ch["changed"]:
                continue
            e = self.build(d, ch, "sensor", None, [], t, "presence")
            self.log.add(e)
            self.phone.copy_home([e])
            self.note_action(d, t)
            n += 1
        return n

    def set_window_sensors(self, rooms):
        """windowSensors of the profile (agreed 2026-11-23): only these rooms' windows carry an open/close sensor; None = all"""
        if rooms is None:
            return
        for d in self.house.devices.values():
            if d.type == "window_contact":
                d.sensor = d.roomId in rooms
        self.sync_router(True)

    def where_refusal(self, d):
        from .house import ROOM_LABEL
        s = self.phone.s
        name = lambda r: ROOM_LABEL.get(r, r)
        if s["asleep"]:
            return "The person is asleep: wake them first (Phone panel, Wake up)"
        if s["place"] != "home":
            where = f'on the way ({self.phone.places[s["place"]]["label"]})' if s["trip"] else f'at {self.phone.places[s["place"]]["label"]}'
            return f'The person is {where}, not at home: use Control from "Phone app", or travel home first'
        ok = s["room"] == d.roomId
        if not ok:
            here = f'in {name(s["room"])}' if s["room"] else "at home, room unknown"
            return f"The person is {here}, not in {name(d.roomId)}: move them there first (Phone panel, Go to room), or use the phone app"
        return None

    def use_front_door(self, t0):
        h = self.house
        lock, door = h.device("entryway.lock"), h.device("entryway.door_contact")
        n = 0

        def put(d, cap, attr, v, source, cmd, sec):
            nonlocal n
            if not d:
                return
            ch = d.set(cap, attr, v)
            if not ch["changed"]:
                return
            self.record(d, ch, source, cmd, [], t0 + sec * 1000, "physical" if source == "command" else None)
            n += 1

        put(lock, "lock", "lock", "unlocked", "command", "unlock", 0)
        self.front_door_until = max(self.front_door_until, t0 + FRONT_DOOR["closeSec"] * 1000)  # busy at the door till then
        put(door, "contactSensor", "contact", "open", "manual", None, FRONT_DOOR["openSec"])
        put(door, "contactSensor", "contact", "closed", "manual", None, FRONT_DOOR["closeSec"])
        if FRONT_DOOR["autoLock"]:
            put(lock, "lock", "lock", "locked", "device", None, FRONT_DOOR["lockSec"])
        return n

    def run(self, device_id, cap, cmd, args=(), channel="physical"):
        """a command: one log line per changed value; a refused command logs nothing and leaves the reason in last_refusal"""
        d = self.house.device(device_id)
        args = list(args)
        self.last_refusal = None
        why = self.where_refusal(d) if channel == "physical" else HAND_ONLY.get((d.type, cmd))
        if why:
            self.last_refusal = why
            return 0
        return self.apply(d, cap, cmd, args, "command", None, channel)

    def apply(self, d, cap, cmd, args, source, time=None, channel=None, reason=None):
        """what a command does to the device, given by a person (source command) or by a schedule (source device); lines written"""
        changes = [ch for ch in (d.set(c, a, v) for c, a, v in d.effects(cap, cmd, args)) if ch["changed"]]
        if d.type in OP_STATE and cmd == "setMachineState" and any(ch["attribute"] == "machineState" for ch in changes):
            st = args[0] if args else None
            if st == "run":
                if d.aux.get("remain") is None:  # a new job: the device sets its length
                    d.aux["remain"] = self.cycle_minutes(d)
                changes.append(d.set(OP_STATE[d.type][0], "completionTime", iso_local(self.clock.now() + d.aux["remain"] * MIN_MS)))
            elif st == "stop":
                d.aux["remain"] = None
        for ch in changes:
            self.record(d, ch, source, cmd if source == "command" else None, args if source == "command" else [], time, channel, reason)
        if d.type in ("heating_cooling_unit", "floor_heating"):
            on_off = [ch for ch in changes if ch["attribute"] in ("switch", "thermostatMode")]
            if on_off:
                self.door_after_mode(d, on_off[0]["previousValue"] not in (None, "off"))
        if cap == "sim.heatingTimer":
            now = self.clock.now()
            for ch in changes:
                d.aux[ch["attribute"]] = now + ch["value"] * MIN_MS if ch["value"] else None
        if d.type == "robot_vacuum" and cmd == "start" and changes and changes[0]["previousValue"] != "paused":
            d.aux["run"] = 0  # a new cleaning; after a pause, or told to start while running, it goes on with the old one
        if d.aux.get("offAt") is not None and d.type != "heating_cooling_unit" and self.is_off(d):
            d.aux["offAt"] = None  # a sleep timer ends when the device is switched off by hand [assume]; the AC's is by the clock
        return len(changes)

    @staticmethod
    def is_off(d):
        cap, attr, off = RESERVE_OFF[d.type]["off"]
        return d.get(cap, attr) == off

    def reserve_off(self, device_id, minutes, channel="physical"):
        """the person sets a running device to switch itself off, counted from this minute; a new one replaces the last
        [assume]. The air conditioner writes its list of schedules; 1 = set, 0 = refused"""
        d = self.house.device(device_id)
        R, minutes = RESERVE_OFF.get(d.type), int(minutes)
        self.last_refusal = None
        if R is None:
            self.last_refusal = f"{d.type} has no off reservation"
        elif channel == "mobile_app" and not R["app"]:
            self.last_refusal = f"the off time of the {d.type} is set on the device itself"
        elif not 1 <= minutes <= R["maxMin"]:
            self.last_refusal = f"{d.type}: 1 to {R['maxMin']} minutes"
        elif minutes not in R.get("only", (minutes,)):
            self.last_refusal = f"{d.type}: only {', '.join(map(str, R['only']))} minutes"
        elif channel == "physical":
            self.last_refusal = self.where_refusal(d)
        if not self.last_refusal and self.is_off(d):
            self.last_refusal = f"{device_id} is off"
        if self.last_refusal:
            return 0
        d.aux["offAt"] = self.clock.now() // MIN_MS * MIN_MS + minutes * MIN_MS
        if d.type == "heating_cooling_unit":
            if not self.schedules.set_timer(d, d.aux["offAt"], channel):  # its list is full
                d.aux["offAt"] = None
                return 0
        else:
            self.note_action(d)
        return 1

    def fill_humidifier(self, device_id):
        """the person fills the tank, at the humidifier; no SmartThings line. 1 = done, 0 = refused"""
        d = self.house.device(device_id)
        self.last_refusal = self.where_refusal(d)
        if d.type != "humidifier":
            self.last_refusal = f"{d.type} has no water tank"
        if self.last_refusal:
            return 0
        d.aux["waterG"] = PHYS["humidifier"]["tankG"]
        return 1

    def step_humidifiers(self, t):
        """out of water: the humidifier switches itself off (Miro: mist stops, then the power goes off by itself); only that
        shows in SmartThings [assume: no line of its own for the empty tank, none found]"""
        for d in self._humidifiers:
            if d.get("switch", "switch") == "on" and d.aux.get("waterG", 1) <= 0:
                d.aux["offAt"] = None
                self.record(d, d.set("switch", "switch", "off"), "device", None, [], t, None, "no_water")

    def step_reservations(self, t):
        """off reservations due: the device switches itself off (actor device, reason reservation as the floor heating's). The air
        conditioner's are in its list of schedules"""
        for d in self._reservable:
            at = d.aux.get("offAt")
            if at is None or t < at or d.type == "heating_cooling_unit":
                continue
            d.aux["offAt"] = None
            if self.is_off(d):
                continue
            d.aux["offFired"] = at
            self.record(d, d.set(*RESERVE_OFF[d.type]["off"]), "device", None, [], t, None, "reservation")

    def door_after_mode(self, d, was_on):
        """door rule (agreed 2026-11-04): a room's heating / cooling switched on at home closes its door; switched on from
        outside (app or a reservation while away) leaves it open; the door opens when no unit of the room runs"""
        units = [self.house.at(d.roomId, t) for t in ("heating_cooling_unit", "floor_heating")]
        running = any(u is not None and unit_on(u) for u in units)
        ps = self.phone.s
        if not running:
            self.house.door_closed[d.roomId] = False
        elif unit_on(d) and not was_on and not self.house.door_closed.get(d.roomId):
            self.house.door_closed[d.roomId] = ps["place"] == "home" and not ps["trip"]

    def cycle_minutes(self, d):
        """length of a washer / dryer / dishwasher job in minutes. Dryer: Samsung 9 kg dryer, standard course 1 h 40 min
        for 4 kg; a small load ends early when dry, a large one adds 16-50 min near the end (samsungsvc.co.kr/solution/1052607).
        Small 60-100 min uniform and delicate 80 + 0-20 min are our own choices (no source); large: 16-50 min triangular,
        mode 16 (longer additions rarer)."""
        mode = d.get("mode", "mode")
        if d.type == "washer":
            return CYCLE_MINUTES["washer"].get(mode, 60)
        if d.type == "dishwasher":
            return CYCLE_MINUTES["dishwasher"]["normal"]
        r = self.rng.random
        if mode == "delicate":
            return js_round(80 + 20 * r())
        w = self.dryer_load or dict(standard=1)
        x, load = r() * sum(w.values()), "standard"
        for k, v in w.items():
            x -= v
            if x <= 0:
                load = k
                break
        if load == "small":
            return js_round(60 + 40 * r())
        if load == "large":
            return js_round(100 + 50 - 34 * math.sqrt(r()))
        return 100

    def set_value(self, device_id, cap, attr, value):
        """a value set directly: hand-made states (windows, doors), a doorbell push, a manual sensor reading"""
        d = self.house.device(device_id)
        self.last_refusal = None
        if d.type == "occupancy_sensor" and attr == "presence":
            ph = self.phone
            if value == "present":
                if ph.s["place"] != "home":
                    self.last_refusal = f'The person is at {ph.places[ph.s["place"]]["label"]}: they have to travel home first (Phone panel)'
                    return 0
                return ph.move_room(d.roomId)
            if d.roomId == ph.s["room"]:
                if ph.s["asleep"]:
                    self.last_refusal = "The person is asleep in this room: wake them first"
                    return 0
                ph.s["room"] = None
                return self.set_presence(None)
            return 0
        if d.type in HAND_RECORDED:
            why = self.where_refusal(d)
            if why:
                self.last_refusal = why
                return 0
        sensed = next((x for x in SENSOR_ATTRS.get(d.type, ()) if x[0] == cap and x[1] == attr), None)
        if sensed:
            room = self.house.env.rooms[d.roomId]
            room[sensed[2]] = value
            if sensed[2] == "humidity":
                room["vapor"] = vapor_from_rh(value, room["temperature"])
            d.aux.setdefault("lastReport", {})[sensed[2]] = self.clock.now()
            k = f"{d.id}|{cap}.{attr}"
            self.last_raw[k] = value
            self.last_saved[k] = value
        ch = d.set(cap, attr, value)
        if d.type == "doorbell":
            self.record(d, ch, "event", None, [])
            return 1
        if not ch["changed"]:
            return 0
        self.record(d, ch, "manual", None, [])
        return 1

    # ----- time passing -----
    def tick(self):
        """advance the world in 1-minute steps up to the clock"""
        now = self.clock.now()
        if self.last_step is None or now < self.last_step - PHYS["stepMs"]:
            self.last_step = now
            return 0
        n = 0
        p = self.pending
        while self.last_step + PHYS["stepMs"] <= now:
            frm = self.last_step
            self.last_step += PHYS["stepMs"]
            if p["openDay"] is None:
                p["openDay"] = start_of_day(frm)
                p["rangeStart"] = frm
            self.step_once(self.last_step)
            while self.last_step >= p["openDay"] + DAY_MS + MAX_AFTER_MIN * MIN_MS:
                self.close_day(p["openDay"] + DAY_MS)
            n += 1
        return n

    def jump_to(self, ms):
        gap = abs(ms - self.clock.now())
        self.flush()
        self.clock.set_to(ms)
        self.last_step = ms
        if gap > 6 * 3600000:
            self.house.env.settle(ms)
            self.house.sync_sensors()

    def flush(self):
        if self.pending["openDay"] is not None and self.last_step is not None:
            self.close_day(min(self.last_step, self.pending["openDay"] + DAY_MS), True)

    def close_day(self, end_ms, partial=False):
        """choose which of the day's sensor reports to save, add exactly N background lines, write them to the log"""
        p = self.pending
        day_start = p["openDay"]
        range_start = max(p["rangeStart"] if p["rangeStart"] is not None else day_start, day_start)
        today = [r for r in p["raw"] if r["t"] < end_ms]
        later = [r for r in p["raw"] if r["t"] >= end_ms]
        # action windows per room, for a quick "inside a window" check
        win = {}
        for a in p["actions"]:
            for room in a["rooms"]:
                win.setdefault(room, []).append((a["frm"], a["to"]))
        merged = {}
        for room, iv in win.items():
            iv.sort()
            m = []
            for a, b in iv:
                if m and a <= m[-1][1]:
                    m[-1][1] = max(m[-1][1], b)
                else:
                    m.append([a, b])
            merged[room] = ([x[0] for x in m], [x[1] for x in m])

        def in_window(r):
            m = merged.get(r["entry"]["roomId"])
            if not m:
                return False
            i = bisect.bisect_right(m[0], r["t"]) - 1
            return i >= 0 and r["t"] <= m[1][i]

        keys = self._sensor_keys
        N = max(0, int(self.background_per_day or 0))
        A = len(keys)
        span = end_ms - range_start
        events = [(r["t"], 0, i, r) for i, r in enumerate(today)]
        if A and span > 0:
            for i, k in enumerate(keys):
                count = N // A + (1 if i < N % A else 0)
                for j in range(count):
                    events.append((range_start + math.floor(((j + 0.5) / count) * span / MIN_MS) * MIN_MS, 1, len(events), k))
        events.sort(key=lambda x: (x[0], x[1], x[2]))
        saved = []
        for t, kind, _, x in events:
            if kind == 0:
                entry, key, ek = x["entry"], x["key"], x["ek"]
                v = entry["value"]
                self.last_raw[key] = v
                if LOG_POLICY == "device":
                    # kept when it moved at least the sensor's threshold from the last kept value (2026-12-04): reports
                    # sent only because the report interval ran out (maxMin) with a smaller change are not kept
                    last = self.last_saved.get(key)
                    if last is None:
                        reason = "initial"
                    else:
                        cfg = PHYS["report"][ek]
                        th = cfg.get("th")
                        if th is not None and cfg.get("rel"):
                            th = max(th, abs(last) * cfg["rel"])
                        moved = v != last if th is None else abs(v - last) >= th - 1e-9
                        reason = "change" if moved else None
                else:
                    reason = "action_window" if in_window(x) else big_change(ek, self.last_saved.get(key), v)
                if reason:
                    e = dict(entry)
                    e["previousValue"] = self.last_saved.get(key)
                    e["reason"] = reason
                    saved.append(e)
                    self.last_saved[key] = v
            else:
                d, cap, attr, ek, key = x
                v = self.last_raw.get(key)
                if v is None:
                    v = d.get(cap, attr)
                saved.append(self.build(d, dict(capability=cap, attribute=attr, value=v, previousValue=self.last_saved.get(key)),
                                        "sensor", None, [], t, "background"))
                self.last_saved[key] = v
        # write in time order
        L = self.log
        i0 = bisect.bisect_left(L.times, day_start)
        tail = L.entries[i0:] + saved
        tail.sort(key=lambda e: e["_t"])
        del L.entries[i0:]
        del L.times[i0:]
        L.entries.extend(tail)
        L.times.extend(e["_t"] for e in tail)
        self.phone.copy_home(saved)
        p["raw"] = later
        p["actions"] = [a for a in p["actions"] if a["to"] >= end_ms]
        if partial:
            p["openDay"] = p["rangeStart"] = None
        else:
            p["openDay"] = day_start + DAY_MS
            p["rangeStart"] = p["openDay"]
        self.phone.prune(p["openDay"] if p["openDay"] is not None else self.last_step)
        return len(saved)

    def step_once(self, t):
        self.step_devices(t)
        self.house.env.step(t, 1)
        self.report_sensors(t)
        self.phone.step(t)

    def step_floor_heating(self, t):
        """floor heating: reservations fire at their minute (source device, reason reservation); the room thermostat opens
        the valve below setpoint - band and closes it at setpoint + band (thermostatOperatingState heating / idle)"""
        band = PHYS["envelope"]["floor"]["bandK"]
        for d in self._floor:
            for timer, mode in (("onTimer", "heat"), ("offTimer", "off")):
                at = d.aux.get(timer)
                if at is not None and t >= at:
                    d.aux[timer] = None
                    was_on = d.get("thermostatMode", "thermostatMode") != "off"
                    for c, a, v in (("sim.heatingTimer", timer, 0), ("thermostatMode", "thermostatMode", mode)):
                        ch = d.set(c, a, v)
                        if ch["changed"]:
                            e = self.build(d, ch, "device", None, [], t, "reservation")
                            self.log.add(e)
                            self.phone.copy_home([e])
                    self.door_after_mode(d, was_on)
            st = d.get("thermostatOperatingState", "thermostatOperatingState")
            if d.get("thermostatMode", "thermostatMode") != "heat":
                new = "idle"
            else:
                air, sp = self.house.env.rooms[d.roomId]["temperature"], d.get("thermostatHeatingSetpoint", "heatingSetpoint")
                new = "heating" if air < sp - band else ("idle" if air >= sp + band else st)
            if new != st:
                ch = d.set("thermostatOperatingState", "thermostatOperatingState", new)
                e = self.build(d, ch, "device", None, [], t, None)
                self.log.add(e)
                self.phone.copy_home([e])

    def step_devices(self, t):
        self.step_floor_heating(t)
        self.step_reservations(t)
        self.schedules.step(t)
        self.step_humidifiers(t)
        for d in self._auto_off:
            c, at, off_v = ("switch", "switch", "off") if d.type == "stove" else ("mode", "mode", "off")
            on = d.get(c, at) != off_v
            d.aux["onMin"] = d.aux.get("onMin", 0) + 1 if on else 0
            if on and d.aux["onMin"] >= AUTO_OFF_MIN[d.type]:
                e = self.build(d, d.set(c, at, off_v), "device", None, [], t, "auto_off")
                self.log.add(e)
                self.phone.copy_home([e])
                d.aux["onMin"] = 0

        def log_if(d, c, a, v, loud):
            ch = d.set(c, a, v)
            if ch["changed"] and loud:
                self.record(d, ch, "device", None, [], t)

        for d in self._cycle:
            cap, job, _, done = OP_STATE[d.type]
            if d.get(cap, "machineState") == "run":
                d.aux["remain"] = max(0, (d.aux.get("remain") or 0) - 1)
                if d.aux["remain"] == 0:
                    d.aux["remain"] = None
                    log_if(d, cap, job, done, True)
                    log_if(d, cap, "machineState", "stop", True)
        for d in self._robot:
            # aux["charge"] is the battery itself, in minutes of charging (0-300); the attribute is what the robot reported last, every 5% (2026-12-31: before, previousValue
            # and status showed values of minutes that no line had told)
            st, told = d.get("robotCleanerOperatingState", "operatingState"), d.get("battery", "battery")
            bat = nb = d.aux.setdefault("charge", told * ROBOT_CHARGE_MIN // 100)
            d.aux["paused"] = d.aux.get("paused", 0) + 1 if st == "paused" else 0
            if d.aux["paused"] >= ROBOT_PAUSE_MIN:
                log_if(d, "robotCleanerOperatingState", "operatingState", "seekingCharger", True)
                d.aux["seek"] = 0
            elif st == "running":
                d.aux["run"] = d.aux.get("run", 0) + 1
                nb = max(0, bat - ROBOT_CHARGE_MIN // ROBOT_RUN_MIN)
                if d.aux["run"] >= 45 or nb <= 0.15 * ROBOT_CHARGE_MIN:
                    log_if(d, "robotCleanerOperatingState", "operatingState", "seekingCharger", True)
                    d.aux["seek"] = 0
            elif st == "seekingCharger":
                d.aux["seek"] = d.aux.get("seek", 0) + 1
                if d.aux["seek"] >= 2:
                    log_if(d, "robotCleanerOperatingState", "operatingState", "docked", True)
                    d.aux["seek"] = 0
            elif st == "docked" and bat < ROBOT_CHARGE_MIN:
                nb = bat + 1
            d.aux["charge"], nb = nb, nb * 100 // ROBOT_CHARGE_MIN
            if nb // 5 != told // 5 or nb == 100:
                log_if(d, "battery", "battery", nb, True)
        for d in self._oven:
            target, cur = d.get("temperatureSetpoint", "temperatureSetpoint"), d.get("temperatureMeasurement", "temperature")
            room_t = js_round(self.house.env.rooms[d.roomId]["temperature"])
            if d.get("mode", "mode") != "off":
                nxt = min(target, cur + 8)
                ms, job = "running", ("cooking" if nxt >= target - 5 else "preheat")
            else:
                nxt = max(room_t, cur - 3)
                ms, job = "ready", "ready"
            log_if(d, "temperatureMeasurement", "temperature", nxt, False)
            log_if(d, "ovenOperatingState", "machineState", ms, True)
            log_if(d, "ovenOperatingState", "ovenJobState", job, True)

    def report_sensors(self, t):
        rooms = self.house.env.rooms
        rep, jit = PHYS["report"], PHYS["jitter"]
        hb0 = PHYS["heartbeatMin"]
        g = self.gauss
        for d, cap, attr, ek, key in self._sensors:
            e = rooms[d.roomId]
            lr = d.aux.setdefault("lastReport", {})
            cfg, j = rep[ek], jit[ek]
            v = e[ek] + (e[ek] * j if ek == "illuminance" else j) * g()
            hb = cfg.get("maxMin", hb0) * MIN_MS
            v = round_to(max(0, min(100, v) if ek == "humidity" else v), cfg["dec"])
            if cfg["dec"] == 0:
                v = int(v)
            prev, last = d.get(cap, attr), lr.get(ek)
            th = max(cfg["th"], abs(prev or 0) * cfg["rel"]) if cfg.get("rel") else cfg["th"]
            # 1e-9: rounded values differ by e.g. 21.4 - 21.3 = 0.0999999..., which must count as a 0.1 step
            if prev is None or last is None or abs(v - prev) >= th - 1e-9 or t - last >= hb:
                entry = self.build(d, d.set(cap, attr, v), "sensor", None, [], t)
                self.pending["raw"].append(dict(t=t, entry=entry, key=key, ek=ek))
                lr[ek] = t
