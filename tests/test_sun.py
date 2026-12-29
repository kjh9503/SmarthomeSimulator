"""Sun on the roof of a top floor and shade of the wall round a window (house.py). Run: python3 tests/test_sun.py"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from smarthome_sim import house as H  # noqa: E402
from smarthome_sim.simulator import Simulator  # noqa: E402
from smarthome_sim.timeutil import local_ms  # noqa: E402

H1 = 3600000


class Roof(unittest.TestCase):
    def test_warm_in_the_sun_cold_at_night(self):
        for month in (0, 6):
            days = [local_ms(2026, month, d) for d in range(1, 29)]
            self.assertTrue(all(-2.1 < H.roof_air(d, 20) - 20 < -1.9 for d in days))  # midnight: the sky only
            noon = [H.roof_air(d + 13 * H1, 20) - 20 for d in days]
            self.assertGreater(max(noon), 8)
            self.assertLess(max(noon), 30)

    def test_only_the_top_floor(self):
        t = {}
        for top in (False, True):
            for absorb in (0.0, 0.7):
                old, H.PHYS["roof"]["absorb"] = H.PHYS["roof"]["absorb"], absorb
                s = Simulator("3room-A", local_ms(2026, 6, 10), seed=1)
                env = s.house.env
                env.building, env.top_floor = H.building_envelope(1995), top
                for i in range(3 * 1440):
                    env.step(local_ms(2026, 6, 10) + i * 60000, 1)
                t[top, absorb] = env.rooms["living_room"]["temperature"]
                H.PHYS["roof"]["absorb"] = old
        self.assertEqual(t[False, 0.0], t[False, 0.7])
        self.assertGreater(t[True, 0.7], t[True, 0.0])


class Window(unittest.TestCase):
    def test_shade_of_the_wall(self):
        for month in (0, 5):
            t = local_ms(2026, month, 14) + 12 * H1
            bare = H.sun_on_window("S", t)
            large, small = H.sun_on_window("S", t, pane=(2.7, 2.1)), H.sun_on_window("S", t, pane=(1.0, 1.0))
            self.assertTrue(0.7 * bare < small < large < bare)

    def test_recess_view(self):
        self.assertAlmostEqual(H.recess_view(1.0, 1.0, 1.0), 0.1998, 3)  # textbook value, unit squares one apart
        self.assertGreater(H.recess_view(3.0, 2.1, 0.001), 0.99)

    def test_which_windows(self):
        env = Simulator("3room-A", local_ms(2026, 0, 1), seed=1).house.env
        self.assertTrue(env.real_balcony)
        self.assertIsNone(env.pane("living_room"))
        self.assertIsNone(env.pane("balcony"))
        self.assertIsNotNone(env.pane("room1"))


if __name__ == "__main__":
    unittest.main()
