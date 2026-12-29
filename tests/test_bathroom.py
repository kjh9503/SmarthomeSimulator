"""Water left in the bathroom after a shower, the bathroom door, the humidifier's tank and timer. Run: python3 tests/test_bathroom.py"""
import json
import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from smarthome_sim import Simulator
from smarthome_sim.agent import AgentRunner
from smarthome_sim.house import PHYS
from smarthome_sim.timeutil import local_ms

M = 60000
T = local_ms(2026, 0, 12, 8)


class Bathroom(unittest.TestCase):
    def shower(self, door, hours=14):
        """humidity before, h -> humidity after an 11 min shower at 08:00 with 15 min of fan; water left (g); living room"""
        s = Simulator("3room-A", T - 2 * 86400000, seed=1)
        env = s.house.env
        for i in range(2 * 1440):
            env.step(T - 2 * 86400000 + i * M, 1)
        before = env.rooms["bathroom"]["humidity"]
        env.shower, env.bath_fan["bathroom"], env.bath_door["bathroom"] = ("bathroom", T + 11 * M), T + 26 * M, PHYS["bathWater"]["doorM"][door]
        rh, left = {}, {}
        for i in range(hours * 60):
            env.step(T + i * M, 1)
            if (i - 10) % 60 == 0:
                rh[(i - 10) // 60], left[(i - 10) // 60] = env.rooms["bathroom"]["humidity"], env.rooms["bathroom"]["wetG"]
        return before, rh, left

    def test_dries_slowly_and_faster_with_the_door_open(self):
        r = {d: self.shower(d) for d in ("closed", "ajar", "open")}
        for before, rh, left in r.values():
            self.assertEqual(left[0], PHYS["bathWater"]["leftG"])
            self.assertGreater(rh[0], 75 if rh is r["open"][1] else 85)
            self.assertGreater(rh[1], before + 10)
            self.assertTrue(all(left[h + 1] <= left[h] for h in range(12)))
        for h in (2, 3, 4):
            self.assertLess(r["open"][2][h], r["ajar"][2][h])
            self.assertLess(r["ajar"][2][h], r["closed"][2][h])
        self.assertLess(r["open"][2][4], 10)
        self.assertGreater(r["closed"][2][4], 50)

    def test_water_is_kept(self):
        """what leaves the tiles is what the air of a closed bathroom gains, less what passes the door and the frames"""
        s = Simulator("3room-A", T, seed=1)
        env = s.house.env
        env.step(T, 1)
        e = env.rooms["bathroom"]
        e["wetG"] = 385
        a, g = e["vapor"], e["wetG"]
        env.step(T + M, 1)
        vol = s.house.room_profile("bathroom")["areaM2"] * PHYS["ceilingM"]
        self.assertGreater(g - e["wetG"], 1)
        self.assertAlmostEqual((e["vapor"] - a) * vol / 1.36, g - e["wetG"], delta=0.3 * (g - e["wetG"]))

    def test_the_door_is_the_persons_habit(self):
        with open(os.path.join(ROOT, "profiles", "test_office.json"), encoding="utf-8") as f:
            P = json.load(f)
        for habit, width in ((None, 0.05), ("open", 0.9), ("closed", 0.0)):
            P["showerHabits"].pop("doorAfter", None)
            if habit:
                P["showerHabits"]["doorAfter"] = habit
            with tempfile.TemporaryDirectory() as d:
                r = AgentRunner(P, d, days=2, log=lambda *a: None)
                r.run()
                self.assertEqual(r.sim.house.env.bath_door["bathroom"], width)


class Humidifier(unittest.TestCase):
    def setUp(self):
        self.s = Simulator("3room-A", T, seed=1)
        self.d, self.h = "room1.humidifier", self.s.house.device("room1.humidifier")
        self.s.phone.move_room("room1")
        self.s.house.env.rooms["room1"]["humidity"] = 20

    def minutes(self, n):
        for _ in range(n):
            self.s.clock.set_to(self.s.clock.now() + M)
            self.s.tick()

    def state(self):
        return self.h.get("switch", "switch")

    def test_stops_when_empty_and_runs_again_when_filled(self):
        self.s.run(self.d, "humidifierMode", "setHumidifierMode", ["high"])
        self.s.run(self.d, "switch", "on")
        self.minutes(10)
        used = PHYS["humidifier"]["tankG"] - self.h.aux["waterG"]
        self.assertTrue(0 < used <= 50.01)
        self.h.aux["waterG"] = 10
        self.minutes(5)
        self.assertEqual((self.h.aux["waterG"], self.state()), (0, "off"))
        line = [e for e in self.s.log.entries if e["deviceId"] == self.d][-1] if hasattr(self.s.log, "entries") else None
        if line:
            self.assertEqual((line["value"], line["source"], line["reason"]), ("off", "device", "no_water"))
        self.s.run(self.d, "switch", "on")
        self.minutes(2)
        self.assertEqual(self.state(), "off")
        self.s.phone.move_room("living_room")
        self.assertEqual(self.s.fill_humidifier(self.d), 0)  # only at the humidifier
        self.s.phone.move_room("room1")
        self.assertEqual(self.s.fill_humidifier(self.d), 1)
        self.s.run(self.d, "switch", "on")
        self.minutes(10)
        self.assertEqual(self.state(), "on")

    def test_timer(self):
        self.assertEqual(self.s.reserve_off(self.d, 60), 0)  # it is off
        self.s.run(self.d, "switch", "on")
        self.assertEqual(self.s.reserve_off(self.d, 40), 0)
        self.assertIn("60, 240, 480", self.s.last_refusal)
        self.assertEqual(self.s.reserve_off(self.d, 60, "mobile_app"), 1)
        self.minutes(59)
        self.assertEqual(self.state(), "on")
        self.minutes(1)
        self.assertEqual(self.state(), "off")


if __name__ == "__main__":
    unittest.main()
