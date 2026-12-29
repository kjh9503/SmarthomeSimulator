"""laundry on a rack and water on the window glass (house.py PHYS laundry, glassWater): python3 tests/test_drying.py"""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from smarthome_sim import house as H  # noqa: E402
from smarthome_sim.simulator import Simulator  # noqa: E402
from smarthome_sim.timeutil import local_ms  # noqa: E402

MIN = 60000
T0 = local_ms(2026, 1, 20) + 12 * 60 * MIN


def flat(temp, rh, year=2018):
    s = Simulator("2room-A", T0, seed=1)
    env = s.house.env
    env.building = H.building_envelope(year)
    for e in env.rooms.values():
        e.update(temperature=temp, mass=temp, vapor=H.vapor_from_rh(rh, temp), humidity=rh)
        e.pop("storeRH", None)
        e.pop("floor", None)
    return env


def hang(env, room="living_room"):
    g = H.PHYS["laundry"]["dryKg"] * H.PHYS["laundry"]["waterShare"] * 1000
    env.racks = [dict(room=room, start=T0, leftG=g, totalG=g)]
    return env.racks[0]


def lost(temp, rh, minutes=60):
    env = flat(temp, rh)
    rk = hang(env)
    for i in range(minutes):
        env.step(T0 + i * MIN, 1)
    return rk["totalG"] - rk["leftG"]


class Drying(unittest.TestCase):
    def test_first_minute_is_the_equation(self):
        L = H.PHYS["laundry"]
        lack = H.gkg_from_hpa(H.sat_vapor(20)) - H.gkg_from_hpa(H.vapor_from_rh(50, 20))
        want = L["rate"] * L["dryKg"] * lack / 60
        self.assertLess(abs(lost(20, 50, 1) / want - 1), 0.05)

    def test_cold_or_damp_air_dries_slower(self):
        self.assertGreater(lost(22, 40), 1.5 * lost(10, 40))
        self.assertGreater(lost(22, 40), 1.5 * lost(22, 80))
        self.assertLess(lost(15, 100, 1), 3)

    def test_slows_as_it_dries(self):
        a, b = lost(22, 40, 60), lost(22, 40, 600) - lost(22, 40, 540)
        self.assertGreater(a, 2 * b)

    def test_takes_heat(self):
        wet, dry = flat(22, 40), flat(22, 40)
        hang(wet)
        for i in range(120):
            wet.step(T0 + i * MIN, 1)
            dry.step(T0 + i * MIN, 1)
        self.assertGreater(wet.rack_w["living_room"], 50)
        d = dry.rooms["living_room"]["temperature"] - wet.rooms["living_room"]["temperature"]
        self.assertTrue(0.2 < d < 4, d)

    def test_rack_takes_no_heat_when_dry(self):
        env = flat(22, 40)
        rk = hang(env)
        rk["leftG"] = 0.0
        env.step(T0, 1)
        self.assertEqual(env.rack_w["living_room"], 0)


class Glass(unittest.TestCase):
    def fall(self, year, rh):
        """fall of the vapour in 30 min against the same flat with glass that takes no water"""
        old, out = H.PHYS["glassWater"], []
        for hc in (old["hc"], 0.0):
            H.PHYS["glassWater"] = dict(old, hc=hc)
            env = flat(22, rh, year)
            for i in range(30):
                env.step(T0 + i * MIN, 1)
            out.append(env.rooms["living_room"]["vapor"])
        H.PHYS["glassWater"] = old
        return out[1] - out[0]

    def test_only_damp_rooms_lose_water(self):
        self.assertEqual(self.fall(1995, 25), 0)
        self.assertGreater(self.fall(1995, 80), 0)

    def test_old_glass_takes_more(self):
        self.assertGreater(self.fall(1995, 85), self.fall(2018, 85))


if __name__ == "__main__":
    unittest.main()
