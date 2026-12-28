"""Checks the Python port against numbers produced by the browser simulator (smarthome-sim.html).
Run: python3 -m unittest discover -s tests   (no node needed; the fixtures were made with tools/js_*_fixture.js)"""
import json
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from smarthome_sim import Simulator, outdoor_at
from smarthome_sim.agent import AgentRunner
from smarthome_sim.timeutil import local_ms, MIN_MS

FIX = os.path.join(HERE, "fixtures")


def rel(a, b):
    return abs(a - b) / max(1, abs(a))


class TestAgainstJS(unittest.TestCase):
    def test_outdoor_matches_js(self):
        """outdoor weather, humidity, PM2.5, wind, rain and noise at 600 moments of 2026 (daylight left out since
        2026-11-21: the Python side takes it from the calibrated irradiance; temperature and meanTemperature left out since
        2026-11-26: the Python side adds a day-to-day anomaly; humidity since 2026-12-01, kept at the same vapour pressure; noise since 2026-12-17, removed from the Python side; the browser version is on hold)"""
        for t, o in json.load(open(os.path.join(FIX, "outdoor_js.json"))):
            p = outdoor_at(t)
            for k, v in o.items():
                if k in ("daylight", "temperature", "meanTemperature", "humidity", "noise"):
                    continue
                if isinstance(v, (int, float)) and p[k] is not None:
                    self.assertLess(rel(v, p[k]), 1e-9, (t, k, v, p[k]))
                else:
                    self.assertEqual(v, p[k], (t, k))

    def test_physics_matches_reference(self):
        """every room's true values every 6 h over a scripted 3 days (windows, stove, purifier, TV, lights, heating,
        cooling, humidifier, washer, dryer, dishwasher, robot vacuum, oven, balcony door, speaker, a person moving).
        The reference is the Python simulator's own output (fixtures/physics_ref.json), no longer the browser version:
        after an intended physics change, rewrite it with  python3 tests/test_port.py --write-reference"""
        got = physics_run()
        ref = json.load(open(os.path.join(FIX, "physics_ref.json")))
        self.assertEqual(sorted(ref), sorted(got))
        for m, rooms in ref.items():
            for room, vals in rooms.items():
                for k, v in vals.items():
                    self.assertLess(rel(v, got[m][room][k]), 1e-9, (m, room, k))


def physics_run():
    script = json.load(open(os.path.join(FIX, "physics_script.json")))
    T0 = local_ms(2026, 0, 15)
    s = Simulator("3room-A", T0, seed=1)
    s.where_refusal = lambda d: None
    s.cycle_minutes = lambda d, f=s.cycle_minutes: 60 if d.type == "dryer" else f(d)  # fixed length: no drawn dryer time
    s.jump_to(T0)
    s.phone.move_room("room1")
    ai, got = 0, {}
    for m in range(1, 3 * 1440 + 1):
        while ai < len(script) and script[ai][0] <= m:
            a = script[ai]
            ai += 1
            s.clock.set_to(T0 + a[0] * MIN_MS - MIN_MS + 1000)
            if a[1] == "run":
                if s.house.device(a[2]) is None:
                    continue  # a device this house no longer has
                s.run(a[2], a[3], a[4], a[5] if len(a) > 5 else [], "mobile_app")
            elif a[1] == "set":
                s.set_value(a[2], a[3], a[4], a[5])
            else:
                s.phone.move_room(a[2])
        s.clock.set_to(T0 + m * MIN_MS)
        s.tick()
        if m % 360 == 0:
            got[str(m)] = json.loads(json.dumps(s.house.env.rooms))
    return got


class TestRunner(unittest.TestCase):
    def test_same_seed_same_output(self):
        prof = json.load(open(os.path.join(os.path.dirname(HERE), "profiles", "063.json")))
        outs = []
        for _ in range(2):
            d = tempfile.mkdtemp()
            AgentRunner(prof, d, days=2, log=lambda *a: None, home_log=True).run()
            outs.append([open(os.path.join(d, f)).read() for f in ("home_log.jsonl", "phone_log.jsonl")])
        self.assertTrue(outs[0][0] and outs[0][1])
        self.assertEqual(outs[0], outs[1])


class TestStoredForm(unittest.TestCase):
    def test_expand_restores_full_format(self):
        """the stored phone log, expanded, is byte for byte the full event-formats log of the same run"""
        from smarthome_sim.agent import dumps
        from smarthome_sim.formats import expand
        prof = json.load(open(os.path.join(os.path.dirname(HERE), "profiles", "063.json")))
        dc, df = tempfile.mkdtemp(), tempfile.mkdtemp()
        AgentRunner(prof, dc, days=2, log=lambda *a: None).run()
        AgentRunner(prof, df, days=2, log=lambda *a: None, full_format=True).run()
        stored = open(os.path.join(dc, "phone_log.jsonl"), encoding="utf-8").read().splitlines()
        full = open(os.path.join(df, "phone_log.jsonl"), encoding="utf-8").read().splitlines()
        self.assertEqual(len(stored), len(full))
        self.assertLess(sum(map(len, stored)), 0.6 * sum(map(len, full)))
        self.assertEqual([dumps(expand(json.loads(l))) for l in stored], full)


class TestReservation(unittest.TestCase):
    """off reservations: the device switches itself off at its minute; only the air conditioner writes the reservation"""

    def setUp(self):
        self.t0 = local_ms(2026, 6, 14) + 20 * 60 * MIN_MS
        self.s = Simulator("3room-A", self.t0, seed=1)
        self.s.jump_to(self.t0)
        self.n = len(self.s.phone.events)

    def wait(self, minutes):
        for _ in range(minutes):
            self.s.clock.set_to(self.s.clock.now() // MIN_MS * MIN_MS + MIN_MS)
            self.s.tick()

    def lines(self, device):
        new = [e["payload"] for e in self.s.phone.events[self.n:] if e["source"] == device and e["payload"]["kind"] == "state"]
        self.n = len(self.s.phone.events)
        return [(p["change"]["attribute"], p["change"]["value"], p["actor"]["kind"]) for p in new]

    def test_air_conditioner(self):
        s, ac = self.s, "room1.heating_cooling_unit"
        s.phone.move_room("room1")
        self.assertEqual(s.reserve_off(ac, 40), 0)  # it is off
        s.run(ac, "switch", "on")
        self.assertEqual(s.reserve_off(ac, 40), 1)
        entry = dict(id="1", startTime="2026-07-14T20:40:00+09:00", operations=[dict(commands=[
            dict(component="main", capability="switch", command="off", arguments=[])])], enabled=True, oneTimeSchedule=True)
        self.assertEqual(self.lines(ac), [("switch", "on", "user"), ("reservations", [entry], "user")])
        self.wait(39)
        self.assertEqual(self.lines(ac), [])
        self.wait(1)
        self.assertEqual(self.lines(ac), [("reservations", [], "device"), ("switch", "off", "device")])

    def test_tv_and_purifier(self):
        s, tv, ap = self.s, "living_room.tv", "living_room.air_purifier"
        s.phone.move_room("living_room")
        s.run(tv, "switch", "on")
        self.assertEqual(s.reserve_off(tv, 60, "mobile_app"), 0)  # only on the TV itself
        self.assertEqual(s.reserve_off(tv, 181), 0)
        self.assertEqual(s.reserve_off(tv, 60), 1)
        s.run(ap, "fanSpeedPercent", "setPercent", [60])
        self.assertEqual(s.reserve_off(ap, 60, "mobile_app"), 1)
        n = self.n
        self.wait(60)
        self.assertEqual(self.lines(tv), [("switch", "on", "user"), ("switch", "off", "device")])
        self.n = n
        self.assertEqual(self.lines(ap), [("percent", 60, "user"), ("percent", 0, "device")])
        s.run(tv, "switch", "on")
        s.reserve_off(tv, 30)
        s.run(tv, "switch", "off")
        s.run(tv, "switch", "on")  # switched off by hand: the sleep timer is gone
        self.wait(31)
        self.assertEqual(s.house.device(tv).get("switch", "switch"), "on")
        self.assertEqual(s.reserve_off("room1.lamp", 10), 0)


if __name__ == "__main__" and "--write-reference" in sys.argv:
    json.dump(physics_run(), open(os.path.join(FIX, "physics_ref.json"), "w"), indent=0)
    print("physics_ref.json written")
    sys.exit(0)
if __name__ == "__main__":
    unittest.main()
