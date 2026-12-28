"""Each person's own places (pipeline/sample_places.py). Run: python3 tests/test_places.py"""
import json
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT, os.path.join(ROOT, "pipeline")]
import sample_places as sp
from smarthome_sim import Simulator
from smarthome_sim.phone import PLACES, ROAD_FACTOR, km_between
from smarthome_sim.timeutil import local_ms

PEOPLE = json.load(open(os.path.join(ROOT, "pipeline", "input", "person_places.json")))


class Places(unittest.TestCase):
    def test_same_seed_same_places(self):
        self.assertEqual(sp.draw(7, 1995), sp.draw(7, 1995))

    def test_one_complex_each(self):
        self.assertEqual(len({tuple(p["at"]["home"]) for p in PEOPLE.values()}), len(PEOPLE))

    def test_commute_times(self):
        """share under 20, 20-40, 40-60, over 60 min of 1,000 homes against the survey used for the weights"""
        m = [sp.commute_class_minutes(sp.km(a["home"], a["office"])) for a in (sp.draw(i, 1983 + i % 42)["at"] for i in range(1000))]
        S = sp.COMMUTE_SHARE
        for (a, b), want in zip(((0, 20), (20, 40), (40, 60), (60, 999)), (sum(S[:2]), sum(S[2:4]), sum(S[4:6]), sum(S[6:]))):
            self.assertAlmostEqual(sum(a <= x < b for x in m) / 10, want, delta=5)

    def test_simulator_uses_them(self):
        at = PEOPLE["001"]["at"]
        s = Simulator("3room-A", local_ms(2026, 1, 5, 9, 0), seed=1, places=at); s.phone.travel("office", "subway")
        self.assertEqual(s.phone.s["trip"]["a"], tuple(at["home"]))
        want = km_between(dict(lat=at["home"][0], lng=at["home"][1]), dict(lat=at["office"][0], lng=at["office"][1])) * ROAD_FACTOR
        self.assertAlmostEqual(s.phone.s["trip"]["km"], want, delta=.06)
        self.assertEqual(Simulator("3room-A", 0, seed=1).phone.places, PLACES)  # without places nothing changes


if __name__ == "__main__":
    unittest.main()
