"""Schedules: a device switches itself on or off at a set time, once or on chosen weekdays (schedules.py)"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from smarthome_sim.simulator import Simulator
from smarthome_sim.timeutil import MIN_MS, DAY_MS, day_index, local_ms, ymd

HEAT, AC = "room1.floor_heating", "room1.heating_cooling_unit"
MON = local_ms(2026, 6, 13)  # Monday 13 July 2026


class TestSchedules(unittest.TestCase):
    def setUp(self):
        self.s = Simulator("3room-A", MON - 60 * MIN_MS, seed=1)  # Sunday 23:00
        self.s.jump_to(MON - 60 * MIN_MS)
        self.app = self.s.phone
        self.app.open_app("com.samsung.android.oneconnect")

    def at(self, day, h, m=0):
        """the clock goes to this minute (days since Monday); only the schedules run on the way, the rest of the house stands still"""
        end = MON + day * DAY_MS + (h * 60 + m) * MIN_MS
        t = self.s.clock.now() // MIN_MS * MIN_MS
        while t < end:
            t += MIN_MS
            self.s.clock.set_to(t)
            self.s.schedules.step(t)

    def lines(self, device, n=0):
        return [(e["time"][5:16], e["attribute"], e["value"], e["source"], e["reason"]) for e in self.s.log.entries[n:] if e["deviceId"] == device]

    def test_weekdays(self):
        s, d = self.s, self.s.house.device(HEAT)
        self.assertTrue(self.app.schedule_home(HEAT, "06:30", "on", "weekdays", [["thermostatHeatingSetpoint", "setHeatingSetpoint", [23]]]))
        self.assertTrue(self.app.schedule_home(HEAT, "08:00", "off", "weekdays"))
        self.assertEqual(self.lines(HEAT), [])  # SmartThings keeps it, the thermostat writes nothing
        self.at(7, 12)
        on = [x for x in self.lines(HEAT) if x[1:3] == ("thermostatMode", "heat")]
        off = [x for x in self.lines(HEAT) if x[1:3] == ("thermostatMode", "off")]
        self.assertEqual([x[0] for x in on], [f"07-{k}T06:30" for k in (13, 14, 15, 16, 17, 20)])  # not on the 18th and 19th
        self.assertEqual([x[0] for x in off], [f"07-{k}T08:00" for k in (13, 14, 15, 16, 17, 20)])
        self.assertEqual({x[3:] for x in on + off}, {("device", "reservation")})
        self.assertEqual(d.get("thermostatHeatingSetpoint", "heatingSetpoint"), 23)

    def test_phone_log_says_reservation(self):
        self.app.schedule_home(HEAT, "06:30", "on", "all")
        self.at(0, 6, 31)
        p = [e["payload"] for e in self.app.events if e["source"] == HEAT and e["payload"]["kind"] == "state"][-1]
        self.assertEqual((p["change"]["value"], p["actor"]["kind"], p["actor"]["reason"]), ("heat", "device", "reservation"))

    def test_nobody_needed(self):
        self.app.schedule_home("living_room.robot_vacuum", "11:00", "on", ["mon", "thu"])
        self.app.close_app("com.samsung.android.oneconnect")
        self.app.sleep()
        self.at(3, 12)
        got = [x[0] for x in self.lines("living_room.robot_vacuum") if x[2] == "running"]
        self.assertEqual(got[0], "07-13T11:00")
        self.assertEqual(self.app.schedule_home(HEAT, "07:00"), 0)  # asleep: no phone use

    def test_once_and_nothing_to_do(self):
        lamp = "room1.lamp"
        self.app.schedule_home(lamp, "07:00", "on")
        self.app.schedule_home(lamp, "22:30", "on")  # today's 22:30 has passed: tomorrow; it is on already then, so no line
        self.at(3, 0)
        self.assertEqual([x[0] for x in self.lines(lamp)], ["07-13T07:00"])
        self.assertEqual(self.s.schedules.items[lamp], {})

    def test_every_kind(self):
        for d, on in (("living_room.tv", ()), ("living_room.light", ()), ("room1.humidifier", ()),
                      ("living_room.air_purifier", [["fanSpeedPercent", "setPercent", [40]]])):
            self.assertTrue(self.app.schedule_home(d, "09:00", "on", None, on), (d, self.s.last_refusal))
            self.assertTrue(self.app.schedule_home(d, "10:00", "off"))
        self.at(0, 11)
        for d in ("living_room.tv", "living_room.light", "room1.humidifier", "living_room.air_purifier"):
            self.assertEqual([x[0] for x in self.lines(d)], ["07-13T09:00", "07-13T10:00"], d)

    def test_air_conditioner_list(self):
        cool = [["airConditionerMode", "setAirConditionerMode", ["cool"]], ["thermostatCoolingSetpoint", "setCoolingSetpoint", [20.0]]]
        self.assertEqual(self.app.schedule_home(AC, "18:36", "on", None, cool), "0")
        self.assertEqual(self.app.schedule_home(AC, "07:30", "off", ["wed", "mon"]), "1")
        once = dict(id="0", enabled=True, operations=[dict(triggerTime="2026-07-13T09:36:00Z", commands=[
            dict(component="main", capability="switch", command="on"),
            dict(component="main", capability="airConditionerMode", command="setAirConditionerMode", arguments=["cool"]),
            dict(component="main", capability="thermostatCoolingSetpoint", command="setCoolingSetpoint", arguments=[20.0])])])
        week = dict(id="1", enabled=True, operations=[dict(triggerTime="2026-07-12T22:30:00Z", commands=[
            dict(component="main", capability="switch", command="off")], daysOfWeek=["Mon", "Wed"])])
        e = self.s.log.entries[-1]
        self.assertEqual((e["value"], e["source"], e["channel"], e["command"], e["args"]), ([once, week], "command", "mobile_app", "addReservation", [week["operations"], True]))
        n = len(self.s.log.entries)
        self.at(0, 19)  # the one-time entry has run and left the list, the weekly one stays
        got = self.lines(AC, n)
        self.assertEqual(got[0], ("07-13T18:36", "reservations", [week], "device", "reservation"))
        self.assertEqual(got[1], ("07-13T18:36", "switch", "on", "device", "reservation"))
        for _ in range(9):
            self.assertTrue(self.app.schedule_home(AC, "01:00", "off", ["sat"]))
        self.assertEqual(self.app.schedule_home(AC, "02:00", "off"), 0)
        self.assertIn("up to 10", self.s.last_refusal)
        self.assertEqual(self.s.reserve_off(AC, 60, "mobile_app"), 0)  # the off time from now is in the same list
        self.assertIsNone(self.s.house.device(AC).aux["offAt"])

    def test_change_disable_cancel(self):
        lamp = "room1.lamp"
        i = self.app.schedule_home(lamp, "07:00", "on", "all")
        self.app.schedule_home(lamp, "08:00", "off", "all")
        self.at(0, 9)
        self.assertTrue(self.app.reschedule_home(lamp, i, at="07:30"))
        self.at(1, 9)
        self.assertTrue(self.app.reschedule_home(lamp, i, enabled=False))
        self.at(2, 9)
        self.assertTrue(self.app.reschedule_home(lamp, i, enabled=True))  # not made up for at once
        self.at(3, 9)
        self.assertTrue(self.app.unschedule_home(lamp, i))
        self.at(5, 9)
        self.assertEqual([x[0] for x in self.lines(lamp) if x[2] == "on"], ["07-13T07:00", "07-14T07:30", "07-16T07:30"])
        self.assertEqual(self.app.unschedule_home(lamp, i), 0)

    def test_timer_and_schedule_together(self):
        self.app.control_home(AC, "switch", "on")
        self.app.schedule_home(AC, "07:30", "off", "all")
        self.assertEqual(self.app.reserve_home(AC, 30), 1)
        self.assertEqual(self.app.reserve_home(AC, 50), 1)  # set again: the same entry moves
        self.assertEqual(len(self.s.house.device(AC).get("samsungce.airConditionerReservation", "reservations")), 2)
        self.at(0, 0)
        self.assertEqual(self.lines(AC)[-1][:3], ("07-12T23:50", "switch", "off"))

    def test_refusals(self):
        for a in (("room1.window_contact", "07:00"), (HEAT, "25:00"), (HEAT, "7"), (HEAT, "07:00", "on", ["funday"]), (HEAT, "07:00", "on", []),
                  ("living_room.robot_vacuum", "07:00", "off"), ("living_room.air_purifier", "07:00", "on"), (HEAT, "07:00", "off", None, [["thermostatHeatingSetpoint", "setHeatingSetpoint", [20]]]),
                  (HEAT, "07:00", "on", None, [["thermostatMode", "setThermostatMode", ["off"]]]), ("room9.lamp", "07:00")):
            self.assertEqual(self.app.schedule_home(*a), 0, a)
            self.assertTrue(self.s.last_refusal, a)
        self.app.close_app("com.samsung.android.oneconnect")
        self.assertEqual(self.app.schedule_home(HEAT, "07:00"), 0)
        self.assertIn("not in front", self.s.last_refusal)


class TestByAgent(unittest.TestCase):
    def test_action_opens_the_app(self):
        """the engine action, as a behaviour would use it: the person opens SmartThings, sets it, closes the app; the device follows on weekdays"""
        import json
        import tempfile
        from smarthome_sim.agent import AgentRunner
        here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        with open(os.path.join(here, "profiles", "063.json")) as f:
            prof = json.load(f)
        prof["behaviours"].append(dict(id="sched", kind="habit", description="sets the heating for weekday mornings", probability=1, conditions=[],
                                       trigger=dict(kind="daily", window={"from": "10:00", "to": "11:00"}, days=["sun"]), maxPerDay=1, priority=5,
                                       actions=[dict(do="home.schedule", args=dict(device=HEAT, at="06:30", turn="on", days="weekdays"))]))
        out = tempfile.mkdtemp()
        r = AgentRunner(prof, out, days=12, log=lambda *a: None, full_format=True)
        r.run()
        mine = r.sim.schedules.items[HEAT]
        with open(os.path.join(out, "phone_log.jsonl"), encoding="utf-8") as f:
            log = [json.loads(x) for x in f]
        self.assertEqual({tuple(m["days"]) for m in mine.values()}, {("mon", "tue", "wed", "thu", "fri")})
        got = [e for e in log if e["source"] == HEAT and e["payload"].get("actor", {}).get("reason") == "reservation"]
        # every weekday from the first one: a line at 06:30, or the heating was on already
        lines = [e for e in log if e["source"] == HEAT and e["payload"]["kind"] == "state" and e["payload"]["change"]["attribute"] == "thermostatMode"]
        modes = [(0, lines[0]["payload"]["change"]["previousValue"])] + [(e["timestamp"], e["payload"]["change"]["value"]) for e in lines]
        set_at = [e["timestamp"] for e in log if e["source"] == "com.samsung.android.oneconnect" and local_ms(2026, 0, 4, 10) <= e["timestamp"]]
        n = 0
        for day in range(12):
            t = local_ms(2026, 0, 1 + day, 6) + 30 * MIN_MS
            if t < min(set_at) or ymd(day_index(t))[3] not in (1, 2, 3, 4, 5):
                continue
            before = [v for x, v in modes if x < t]
            here_ = [e for e in got if t <= e["timestamp"] < t + MIN_MS and e["payload"]["change"]["attribute"] == "thermostatMode"]
            self.assertEqual(bool(here_), before[-1] == "off", day)
            n += 1
        self.assertGreaterEqual(n, 4)
        self.assertTrue(got)
        self.assertTrue(all(ymd(day_index(e["timestamp"]))[3] in (1, 2, 3, 4, 5) for e in got))
        if os.environ.get("SHOW"):
            print(json.dumps(got[0], ensure_ascii=False), [e["timestamp"] for e in got], mine)


if __name__ == "__main__":
    unittest.main()
