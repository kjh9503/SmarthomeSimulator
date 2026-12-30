"""The phone's battery per model, and a phone that runs out and is switched on again. Run: python3 tests/test_battery.py"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from smarthome_sim import Simulator
from smarthome_sim.formats import compact, expand
from smarthome_sim.phone import PHONES, rates
from smarthome_sim.timeutil import DAY_MS, MIN_MS, local_ms

T = local_ms(2026, 0, 31, 22)
HOME, YOUTUBE = "com.samsung.android.oneconnect", "com.google.android.youtube"


class Battery(unittest.TestCase):
    def setUp(self):
        self.s = Simulator("2room-A", T, seed=1)
        self.p = self.s.phone
        self.s.jump_to(T)
        self.p.move_room("living_room")

    def go(self, minutes):
        for _ in range(minutes):
            self.s.clock.set_to(self.s.clock.now() // MIN_MS * MIN_MS + MIN_MS)
            self.s.tick()

    def die(self):
        self.p.open_app(YOUTUBE)
        self.p.s["battery"] = 0.1
        self.go(1)
        self.assertFalse(self.p.on)
        return self.p.off_since

    def test_rates_give_the_measured_hours(self):
        for name, m in PHONES.items():
            on, off = rates(m["hours"])
            self.assertGreater(off, 0, name)
            for use, hours in zip((2.5, 4, 7), m["hours"]):
                got = 100 / ((use * on + (24 - use) * off) * 60) * 24
                self.assertLess(abs(got / hours - 1), 0.04, (name, use, got, hours))

    def test_drain_and_charge(self):
        for name, m in PHONES.items():
            self.p.set_model(name)
            on, off = rates(m["hours"])
            self.p.s.update(battery=100, charging=False)
            self.go(60)
            self.assertAlmostEqual(self.p.s["battery"], 100 - 60 * off)
            self.p.open_app(YOUTUBE)
            b = self.p.s["battery"]
            self.go(60)
            self.assertAlmostEqual(self.p.s["battery"], b - 60 * on)
            self.p.close_app(YOUTUBE)
            self.p.s.update(battery=0.5, charging=True)
            self.go(m["charge"][0])
            self.assertAlmostEqual(self.p.s["battery"], 80, delta=2)
            self.go(m["charge"][1] - m["charge"][0] + 1)
            self.assertEqual(self.p.s["battery"], 100)

    def test_runs_out(self):
        self.p.bt_connect("Galaxy Buds")
        self.p.media("PLAYING")
        off = self.die()
        end = [(e["type"], e["payload"].get("state") or e["payload"].get("action")) for e in self.p.events if e["timestamp"] == off and e["type"] != "SMARTTHINGS"]
        self.assertEqual(end, [("MEDIA", "STOPPED"), ("CONNECTIVITY", "BT_DISCONNECTED"), ("APP_USAGE", "BACKGROUND"), ("DEVICE_STATE", "SCREEN_OFF"), ("CONNECTIVITY", "DISCONNECTED")])
        n = len(self.p.events)
        for f in (lambda: self.p.open_app(HOME), lambda: self.p.sms("OUTGOING"), lambda: self.p.glance(self.p.now(), 5), lambda: self.p.media("PLAYING"),
                  lambda: self.p.schedule_home("room1.floor_heating", "07:00"), self.p.switch_on):
            self.assertEqual(f(), 0)
        self.assertIn("empty", self.s.last_refusal)
        self.s.run("living_room.light", "switch", "on")  # by hand: works, and the home log has it
        self.assertEqual(self.s.log.entries[-1]["value"], "on")
        self.p.set_activity("WALKING")
        self.go(90)
        self.p.wake()
        self.assertEqual(len(self.p.events), n)  # the phone writes nothing at all

    def test_on_again_has_everything_of_the_home(self):
        off = self.die()
        self.s.run("living_room.light", "switch", "on")
        self.go(30)
        self.s.run("living_room.light", "switch", "off")
        self.p.notify("com.kakao.talk", "Friend", "hi")
        self.p.sms("INCOMING")
        self.p.set_activity("WALKING")
        self.go(60)
        self.p.power(True)
        self.go(5)
        self.assertFalse(self.p.on)  # a Galaxy waits for the power button
        self.assertEqual(self.p.switch_on(), 1)
        t = self.p.now()
        home = [e for e in self.s.log.entries if e["_t"] >= off]
        got = [e for e in self.p.events if e["type"] == "SMARTTHINGS" and e["payload"]["kind"] == "state" and e["timestamp"] >= off]
        self.assertGreater(len(home), 3)
        self.assertEqual(sorted((e["deviceId"], e["attribute"], str(e["value"]), e["_t"] // 1000 * 1000) for e in home),
                         sorted((e["source"], e["payload"]["change"]["attribute"], str(e["payload"]["change"]["value"]), e["timestamp"]) for e in got))
        light = [e for e in got if e["source"] == "living_room.light"]
        self.assertEqual([e["collectedAt"] for e in light], [t, t])
        self.assertLess(light[0]["timestamp"], light[1]["timestamp"])
        self.assertTrue(all(expand(compact(e)) == e for e in got))
        self.assertEqual(self.p.times, sorted(self.p.times))
        late = [e["type"] for e in self.p.events if e["timestamp"] >= t]
        self.assertIn("NOTIFICATION", late)  # the message came when it was on again
        self.assertIn("TELEPHONY", late)
        act = [(e["payload"]["activity"], e["payload"]["transition"], e["payload"]["elapsedRealtimeNanos"]) for e in self.p.events if e["type"] == "ACTIVITY"]
        self.assertEqual(act[-2:], [("STILL", "EXIT", 0), ("WALKING", "ENTER", 0)])  # counted from this start of the phone
        self.assertEqual(self.p.s["wifi"], "Home-WiFi")

    def test_a_week_of_history(self):
        off = self.die()
        self.s.run("living_room.light", "switch", "on")
        self.go(1)
        self.s.clock.set_to(off + 8 * DAY_MS)
        self.s.run("living_room.light", "switch", "off")
        self.p.s["charging"] = True
        self.p.switch_on()
        self.assertEqual([e["payload"]["change"]["value"] for e in self.p.events if e["source"] == "living_room.light" and e["timestamp"] >= off], ["off"])

    def test_steps_stop(self):
        """the hour it ran out in has only the minutes before, and comes when it is on again"""
        self.p.set_activity("WALKING")
        self.go(20)
        self.die()
        self.go(60)
        self.assertEqual([e for e in self.p.events if e["type"] == "HEALTH"], [])
        self.p.s["charging"] = True
        self.p.switch_on()
        h = [e for e in self.p.events if e["type"] == "HEALTH"]
        self.assertEqual(len(h), 1)
        self.assertLessEqual(h[0]["payload"]["sampleCount"], 21)
        self.assertGreater(h[0]["collectedAt"], h[0]["timestamp"])

    def test_activity_over_the_month(self):
        """the first of a month does not start the count again (doubles until 2026-12-31)"""
        self.p.s["charging"] = True
        self.p.set_activity("WALKING")
        self.go(180)  # from 31 January 22:00
        self.p.set_activity("STILL")
        n = [e["payload"]["elapsedRealtimeNanos"] for e in self.p.events if e["type"] == "ACTIVITY"]
        self.assertGreater(n[-1], n[0])

    def test_asleep_music(self):
        self.p.media("PLAYING")
        self.p.sleep()
        self.p.s["battery"] = 0.01
        self.go(1)
        self.assertIsNone(self.p.s["media"])


if __name__ == "__main__":
    unittest.main()
