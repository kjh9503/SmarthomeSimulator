"""top and first floor, and the water of the floor heating (house.py ROOF_FLOOR, WATER_C): python3 tests/test_floors.py"""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from smarthome_sim import house as H  # noqa: E402
from smarthome_sim.simulator import Simulator  # noqa: E402
from smarthome_sim.timeutil import local_ms  # noqa: E402

MIN = 60000


def week(year, top=False, ground=False, month=1):
    """living room after a week without heating, starting at 22 C"""
    t0 = local_ms(2026, month, 10)
    s = Simulator("3room-A", t0, seed=1)
    env = s.house.env
    env.building = H.building_envelope(year)
    env.top_floor, env.ground_floor = top, ground
    for e in env.rooms.values():
        e.update(temperature=22, mass=22)
    for i in range(7 * 1440):
        env.step(t0 + i * MIN, 1)
    return env.rooms["living_room"]["temperature"]


class Floors(unittest.TestCase):
    def test_top_and_first_floor_are_colder_in_winter(self):
        mid = week(1995)
        self.assertLess(week(1995, top=True), mid - 1)
        self.assertLess(week(1995, ground=True), mid - 1)

    def test_better_roof_loses_less(self):
        self.assertLess(week(1995, top=True) - week(1995), week(2023, top=True) - week(2023))

    def test_standards_only_get_stricter(self):
        for a, b in zip(H.ROOF_FLOOR, H.ROOF_FLOOR[1:]):
            self.assertLess(a[0], b[0])
            self.assertGreaterEqual(a[1], b[1])
            self.assertGreaterEqual(a[2], b[2])
        self.assertEqual((H.building_envelope(1995)["uRoof"], H.building_envelope(1995)["uGround"]), (0.41, 0.58))

    def test_water(self):
        for t, w in ((-20, 60), (-10, 60), (-5, 55), (0, 50), (10, 45), (20, 40), (30, 40)):
            self.assertAlmostEqual(H.heating_water(t), w)


if __name__ == "__main__":
    unittest.main()
