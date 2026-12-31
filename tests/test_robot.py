"""Robot vacuum: what it reports of its battery, and what happens after a pause. Run: python3 tests/test_robot.py"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from smarthome_sim import Simulator
from smarthome_sim.timeutil import MIN_MS, local_ms

T, R, CAP = local_ms(2026, 4, 11, 10), "living_room.robot_vacuum", "robotCleanerOperatingState"


class Robot(unittest.TestCase):
    def setUp(self):
        self.s = Simulator("3room-A", T, seed=1)
        self.s.jump_to(T)
        self.s.phone.move_room("living_room")
        self.d = self.s.house.device(R)

    def go(self, minutes):
        for _ in range(minutes):
            self.s.clock.set_to(self.s.clock.now() // MIN_MS * MIN_MS + MIN_MS)
            self.s.tick()

    def do(self, cmd):
        return self.s.run(R, CAP, cmd)

    def lines(self, attribute):
        return [e for e in self.s.log.entries if e["deviceId"] == R and e["attribute"] == attribute]

    def states(self):
        return [(e["value"], (e["_t"] - T) // MIN_MS) for e in self.lines("operatingState")]

    def test_battery_lines_follow_each_other(self):
        self.do("start")
        self.go(200)
        b = self.lines("battery")
        self.assertEqual([e["value"] for e in b[:3]], [99, 94, 89])  # every 5%, one percent a minute in between
        last = 100
        for e in b:
            self.assertEqual(e["previousValue"], last)
            last = e["value"]
        self.assertEqual(last, 100)
        self.assertEqual((b[-1]["_t"] - T) // MIN_MS, 47 + 135)  # 45% used, 3 min for each percent
        # the state every line of the phone carries shows the same battery as the last line
        told = 100
        for e in self.s.phone.events:
            if e["source"] == R and e["payload"]["kind"] == "state":
                c = e["payload"]["change"]
                told = c["value"] if c["attribute"] == "battery" else told
                self.assertEqual(e["payload"]["status"]["components"]["main"]["battery"]["battery"]["value"], told)

    def test_pause_and_back_to_the_station(self):
        self.do("start")
        self.go(10)
        self.do("pause")
        self.go(60)
        self.assertEqual(self.states(), [("running", 0), ("paused", 10), ("seekingCharger", 30), ("docked", 32)])
        e = self.lines("operatingState")[2]
        self.assertEqual((e["source"], e["previousValue"]), ("device", "paused"))

    def test_goes_on_after_a_short_pause(self):
        self.do("start")
        self.go(30)
        self.do("pause")
        self.go(19)
        self.do("start")
        self.go(60)
        self.assertEqual(self.states(), [("running", 0), ("paused", 30), ("running", 49), ("seekingCharger", 64), ("docked", 66)])  # 30 + 15 min
        self.go(60)
        self.do("start")  # a new cleaning is a whole one
        t0 = (self.s.clock.now() - T) // MIN_MS
        self.go(60)
        self.assertEqual(self.states()[-2:], [("seekingCharger", t0 + 45), ("docked", t0 + 47)])

    def test_start_while_running_changes_nothing(self):
        self.do("start")
        self.go(30)
        self.assertEqual(self.do("start"), 0)
        self.go(30)
        self.assertEqual(self.states(), [("running", 0), ("seekingCharger", 45), ("docked", 47)])

    def test_sent_home(self):
        for _ in range(2):  # the way back takes as long the second time
            self.do("start")
            self.go(5)
            t0 = (self.s.clock.now() - T) // MIN_MS
            self.do("goHome")
            self.go(30)
            self.assertEqual(self.states()[-1], ("docked", t0 + 2))


if __name__ == "__main__":
    unittest.main()
