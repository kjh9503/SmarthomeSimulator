"""Schedules (agreed 2026-12-29): a device switches itself on or off at a set time, once or every week on chosen days.

The person sets one in the SmartThings app; from then on nobody has to be there, awake or at home. When it is due the device's lines are
written as the device's own (actor device) with reason "reservation", our mark for off reservations and floor heating too (event-formats-v3.json has
none). Nothing is written when the device already is in that state. It runs on public holidays too: a device knows the weekday, not the holiday.

The air conditioner keeps its schedules itself and SmartThings shows them in samsungce.airConditionerReservation.reservations, up to 10. One entry is
written as on a real wall unit whose schedules were made in the SmartThings app (record of two entries in github.com/fursonek/smooth, pull request 1546,
crates/core/src/ac.rs, read 2026-12-29): {id "0", enabled, operations [{triggerTime in UTC, commands, daysOfWeek ["Mon", ...] only when it repeats}]},
commands addReservation / updateReservation / deleteReservations / enableReservations / disableReservations. The repeating form is from that program's own
code, not from the record. [assume: a one-time entry leaves the list once it has run; a free id is used again; daysOfWeek are the local days].
Other devices: SmartThings keeps the schedule outside the device, so setting one writes no line of the device."""
import datetime as _dt

from .timeutil import DAY_MS, MIN_MS, OFFSET_MS, day_index, ymd

AC_RESERVATION = "samsungce.airConditionerReservation"
DAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]
DAY_SETS = dict(all=DAYS, weekdays=DAYS[:5], weekends=DAYS[5:])  # the words of the phone calendar's repeat
SWITCH = dict(on=("switch", "on", []), off=("switch", "off", []))
# device type -> the command that switches it on / off, and the settings an "on" may bring (capabilities of that device)
KINDS = dict(heating_cooling_unit=dict(SWITCH, settings=("airConditionerMode", "thermostatCoolingSetpoint")),
             floor_heating=dict(on=("thermostatMode", "setThermostatMode", ["heat"]), off=("thermostatMode", "setThermostatMode", ["off"]),
                                settings=("thermostatHeatingSetpoint",)),
             air_purifier=dict(on=None, off=("fanSpeedPercent", "setPercent", [0]), settings=("fanSpeedPercent",)),  # on = a fan speed
             humidifier=dict(SWITCH, settings=("humidifierMode",)),
             robot_vacuum=dict(on=("robotCleanerOperatingState", "start", []), settings=()),  # goes home by itself when done
             light=dict(SWITCH, settings=()), lamp=dict(SWITCH, settings=("switchLevel", "colorTemperature")), tv=dict(SWITCH, settings=()))


def utc_iso(ms):
    return _dt.datetime.fromtimestamp(ms // 1000, _dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_at(at):
    """minutes after midnight of "HH:MM", or None"""
    h, _, m = str(at).partition(":")
    if h.isdigit() and m.isdigit() and len(m) == 2 and int(h) < 24 and int(m) < 60:
        return int(h) * 60 + int(m)
    return None


def parse_days(days):
    """[] = once; else the weekdays in order. None if not understood"""
    if days is None:
        return []
    if isinstance(days, str):
        return DAY_SETS.get(days)
    return [d for d in DAYS if d in days] if days and all(d in DAYS for d in days) else None


def next_due(after, at, days):
    """the first time later than `after` that is `at` minutes after local midnight, on one of `days` (any day when empty)"""
    day = day_index(after)
    for i in range(8):
        due = (day + i) * DAY_MS - OFFSET_MS + at * MIN_MS
        if due > after and (not days or DAYS[(ymd(day + i)[3] - 1) % 7] in days):
            return due


class Schedules:
    def __init__(self, sim):
        self.sim = sim
        self.items = {}  # device id -> {schedule id: dict(id, turn, at, days, first, due, settings, enabled, timer)}

    # ----- what the person does; each returns the schedule's id or True, or 0 with the reason in sim.last_refusal -----
    def add(self, device_id, at, turn="on", days=None, settings=(), channel="mobile_app"):
        d, at, days, settings = self.sim.house.device(device_id), parse_at(at), parse_days(days), [list(s) for s in settings or ()]
        why = self.refusal(d, at, turn, days, settings)
        if why:
            self.sim.last_refusal = why
            return 0
        due = next_due(self.sim.clock.now(), at, days)
        return self.put(d, dict(turn=turn, at=at, days=days, first=due, due=due, settings=settings), channel)

    def refusal(self, d, at, turn, days, settings):
        self.sim.last_refusal = None
        K = d and KINDS.get(d.type)
        if not K:
            return f"{d.type if d else 'no such device'}: no schedules"
        if at is None or days is None:
            return 'a schedule needs a time "HH:MM" and days: none (once), all, weekdays, weekends or a list of mon .. sun'
        if turn not in ("on", "off") or turn not in K:
            return f"{d.type}: cannot be scheduled {turn}"
        if any(len(s) != 3 or s[0] not in K["settings"] for s in settings) or (settings and turn == "off"):
            return f"{d.type}: settings for \"on\" are {', '.join(K['settings']) or 'none'}, each [capability, command, arguments]"
        if K[turn] is None and not settings:
            return f"{d.type}: on needs its {K['settings'][0]}"
        try:
            for c, cmd, a in settings:
                d.effects(c, cmd, a)
        except ValueError as e:
            return f"{d.type}: {e}"
        return None

    def put(self, d, item, channel):
        """a new schedule of the device"""
        mine = self.items.setdefault(d.id, {})
        if d.type == "heating_cooling_unit" and len(mine) >= d.get(AC_RESERVATION, "maxNumberOfReservations"):
            self.sim.last_refusal = f"{d.id} keeps up to {len(mine)} schedules"
            return 0
        i = next(str(n) for n in range(len(mine) + 1) if str(n) not in mine)
        mine[i] = dict(item, id=i, enabled=True)
        self.show(d, "addReservation", [self.operations(d, mine[i]), True], channel)
        return i

    def change(self, device_id, id, at=None, days=False, settings=None, enabled=None, channel="mobile_app"):
        """another time, other days (None = once), other settings, or switched on / off without deleting it"""
        d, it = self.find(device_id, id)
        if not it:
            return 0
        new_at = it["at"] if at is None else parse_at(at)
        new_days = it["days"] if days is False else parse_days(days)
        new_set = it["settings"] if settings is None else [list(s) for s in settings]
        why = self.refusal(d, new_at, it["turn"], new_days, new_set)
        if why:
            self.sim.last_refusal = why
            return 0
        if it.pop("timer", None):  # an off time counted from now, once changed, is an ordinary schedule
            d.aux["offAt"] = None
        if (new_at, new_days, new_set) != (it["at"], it["days"], it["settings"]):
            due = next_due(self.sim.clock.now(), new_at, new_days)
            it.update(at=new_at, days=new_days, settings=new_set, first=due, due=due)
            self.show(d, "updateReservation", [it["id"], self.operations(d, it)], channel)
        if enabled is not None and bool(enabled) != it["enabled"]:
            it["enabled"] = bool(enabled)
            if enabled:  # the times that passed while it was off are not made up for
                it["due"] = next_due(self.sim.clock.now(), it["at"], it["days"])
                if not it["days"]:
                    it["first"] = it["due"]
            self.show(d, "enableReservations" if enabled else "disableReservations", [[it["id"]]], channel)
        return True

    def cancel(self, device_id, id, channel="mobile_app"):
        d, it = self.find(device_id, id)
        if not it:
            return 0
        del self.items[d.id][it["id"]]
        if it.get("timer"):
            d.aux["offAt"] = None
        self.show(d, "deleteReservations", [[it["id"]]], channel)
        return True

    def find(self, device_id, id):
        self.sim.last_refusal = None
        it = self.items.get(device_id, {}).get(str(id))
        if not it:
            self.sim.last_refusal = f"{device_id} has no schedule {id}"
        return self.sim.house.device(device_id), it

    def set_timer(self, d, off_at, channel):
        """the air conditioner's off time counted from now (Simulator.reserve_off): a one-time entry of the same list; setting it again moves it"""
        old = next((s for s in self.items.get(d.id, {}).values() if s.get("timer")), None)
        times = dict(at=(off_at + OFFSET_MS) % DAY_MS // MIN_MS, first=off_at, due=off_at)
        if not old:
            return self.put(d, dict(times, turn="off", days=[], settings=[], timer=True), channel)
        old.update(times)
        self.show(d, "updateReservation", [old["id"], self.operations(d, old)], channel)
        return old["id"]

    # ----- the air conditioner's list -----
    @staticmethod
    def commands(d, it):
        """what the device does, in the order the SmartThings app writes it: switched on, then its settings"""
        first = KINDS[d.type][it["turn"]]
        return ([list(first)] if first else []) + it["settings"]

    def operations(self, d, it):
        op = dict(triggerTime=utc_iso(it["first"]), commands=[dict(component="main", capability=c, command=cmd, **(dict(arguments=list(a)) if a else {}))
                                                              for c, cmd, a in self.commands(d, it)])
        if it["days"]:
            op["daysOfWeek"] = [x.capitalize() for x in it["days"]]
        return [op]

    def show(self, d, command, args, channel):
        """the person changed the schedules: one line with the whole list for the air conditioner, none for other devices"""
        if d.type == "heating_cooling_unit":
            self.sim.record(d, d.set(AC_RESERVATION, "reservations", self.entries(d)), "command", command, args, None, channel)
        else:
            self.sim.note_action(d)

    def entries(self, d):
        return [dict(id=i, enabled=it["enabled"], operations=self.operations(d, it)) for i, it in sorted(self.items[d.id].items(), key=lambda x: int(x[0]))]

    # ----- every minute -----
    def step(self, t):
        if not self.items:
            return
        due = [(it["due"], did, i) for did, mine in self.items.items() for i, it in mine.items() if it["enabled"] and t >= it["due"]]
        for at, did, i in sorted(due):
            d, it = self.sim.house.device(did), self.items[did][i]
            if it["days"]:
                it["due"] = next_due(t, it["at"], it["days"])
            else:
                del self.items[did][i]
                if d.type == "heating_cooling_unit":
                    self.sim.record(d, d.set(AC_RESERVATION, "reservations", self.entries(d)), "device", None, [], t, None, "reservation")
            changed = [self.sim.apply(d, c, cmd, a, "device", t, None, "reservation") for c, cmd, a in self.commands(d, it)]
            if it.get("timer"):
                d.aux["offAt"] = None
                if any(changed):
                    d.aux["offFired"] = at
