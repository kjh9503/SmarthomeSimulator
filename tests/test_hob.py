"""The induction hob and the new flats. Run: python3 tests/test_hob.py"""
import json
import os
import random
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT, os.path.join(ROOT, "pipeline")]
from smarthome_sim import Simulator
from smarthome_sim.timeutil import MIN_MS, local_ms

T, H = local_ms(2026, 0, 14, 18), "kitchen.stove"


class Hob(unittest.TestCase):
    def setUp(self):
        self.s = Simulator("3room-A", T, seed=1)
        self.s.jump_to(T)
        self.s.phone.move_room("kitchen")

    def go(self, minutes):
        for _ in range(minutes):
            self.s.clock.set_to(self.s.clock.now() // MIN_MS * MIN_MS + MIN_MS)
            self.s.tick()

    def lines(self):
        return [(e["value"], e["source"], (e["_t"] - T) // MIN_MS) for e in self.s.log.entries if e["deviceId"] == H]

    def test_app_switches_it_off_but_not_on(self):
        self.assertEqual(self.s.run(H, "switch", "on", [], "mobile_app"), 0)
        self.assertIn("by hand", self.s.last_refusal)
        self.assertEqual(self.s.run(H, "switch", "on"), 1)
        self.go(5)
        self.assertEqual(self.s.run(H, "switch", "off", [], "mobile_app"), 1)
        self.assertEqual([x[0] for x in self.lines()], ["on", "off"])

    def test_switches_itself_off(self):
        self.s.run(H, "switch", "on")
        self.go(200)
        self.assertEqual(self.lines(), [("on", "command", 0), ("off", "device", 90)])

    def test_burns_no_gas(self):
        """CO2 with the hob on is what it is with the hob off; heat and moisture are not"""
        got = []
        for on in (False, True):
            self.setUp()
            if on:
                self.s.run(H, "switch", "on")
            self.go(30)
            got.append(dict(self.s.house.env.rooms["kitchen"]))
        self.assertAlmostEqual(got[0]["co2"], got[1]["co2"], delta=0.02 * got[0]["co2"])
        self.assertGreater(got[1]["temperature"], got[0]["temperature"] + 0.3)
        self.assertGreater(got[1]["vapor"], got[0]["vapor"] + 0.5)


class Homes(unittest.TestCase):
    def test_all_new(self):
        from sample_building import draw
        self.assertEqual({draw(random.Random(i)) for i in range(400)}, set(range(2020, 2026)))
        people = json.load(open(os.path.join(ROOT, "pipeline", "input", "person_places.json")))
        years = [p["completedYear"] for p in people.values()]
        for f in os.listdir(os.path.join(ROOT, "profiles")):
            if f.endswith(".json"):
                years.append(json.load(open(os.path.join(ROOT, "profiles", f)))["building"]["completedYear"])
        self.assertTrue(len(years) >= 104 and min(years) >= 2020 and max(years) <= 2025)


if __name__ == "__main__":
    unittest.main()
