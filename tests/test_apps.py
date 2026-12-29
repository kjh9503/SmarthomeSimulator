"""One app in front, as on a real phone: what is done in an app needs it in front, and only that app can be closed. Run: python3 tests/test_apps.py"""
import json
import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from smarthome_sim import Simulator
from smarthome_sim.agent import AgentRunner
from smarthome_sim.phone import APP_FOR
from smarthome_sim.timeutil import local_ms

T = local_ms(2026, 0, 5, 12)
YOUTUBE = "com.google.android.youtube"


class Phone(unittest.TestCase):
    def setUp(self):
        self.s = Simulator("2room-A", T, seed=1)
        self.p, self.log = self.s.phone, []
        self.p.on_emit = self.log.append
        self.acts = dict(calendar=lambda: self.p.calendar_add("Dentist", T + 86400000, T + 90000000), sms=lambda: self.p.sms("OUTGOING"),
                         camera=self.p.photo, call=lambda: self.p.call("OFFHOOK"),
                         home=lambda: self.p.control_home("living_room.light", "switch", "on"))

    def test_refused_without_the_app(self):
        for front in (None, YOUTUBE):
            if front:
                self.p.open_app(front)
            for k, act in self.acts.items():
                self.log.clear()
                self.assertEqual(act(), 0, k)
                self.assertIn("not in front", self.s.last_refusal)
                self.assertEqual(self.log, [], k)

    def test_done_in_the_app(self):
        self.p.s["installed"] += [a for a in APP_FOR.values() if a not in self.p.s["installed"]]
        for k, act in self.acts.items():
            self.p.open_app(APP_FOR[k])
            self.assertGreater(act(), 0, k)

    def test_comes_by_itself(self):
        self.assertGreater(self.p.sms("INCOMING"), 0)
        self.assertGreater(self.p.call("RINGING"), 0)
        self.assertGreater(self.p.call("IDLE"), 0)
        self.assertGreater(self.p.calendar_enter("From a colleague", T + 86400000, T + 90000000), 0)

    def test_only_the_app_in_front_closes(self):
        self.p.open_app(YOUTUBE)
        self.p.open_app(APP_FOR["calendar"])
        self.assertEqual(self.p.close_app(YOUTUBE), 0)
        self.assertEqual(self.p.s["foreground"], APP_FOR["calendar"])
        self.assertEqual(self.p.close_app(None), 0)
        self.assertGreater(self.p.close_app(APP_FOR["calendar"]), 0)
        self.assertIsNone(self.p.s["foreground"])


class Person(unittest.TestCase):
    def test_goes_back_to_the_app(self):
        """another app came to the front while the person was typing: they go back to the calendar, then it is added"""
        with open(os.path.join(ROOT, "profiles", "test_office.json"), encoding="utf-8") as f:
            P = json.load(f)
        with tempfile.TemporaryDirectory() as d:
            r = AgentRunner(P, d, log=lambda *a: None)
            r.minute_ms, r.sec = T, 0
            r.sim.clock.set_to(T)
            r.phone.wake()
            log, cal = [], APP_FOR["calendar"]
            r.phone.on_emit = lambda e: log.append((e["type"], e["source"], e["text"], e["timestamp"]))
            add = dict(do="phone.calendarAdd", args=dict(title="Dentist", durationMinutes=60, begin=dict(weekday="tue", weeks=1, at="10:00")))
            r.phone.chains += 1
            c = dict(events=[[0, "open", cal], [5000, "open", YOUTUBE], [5000, "do", add], [2000, "closeIf", cal]], i=0, at=T)
            r.chain_events(c, T + 60000, None)
        rows = [(a, b) for a, b, text, _ in log if a == "CALENDAR" or (a == "APP_USAGE" and text == "FOREGROUND")]
        self.assertEqual(rows, [("APP_USAGE", cal), ("APP_USAGE", YOUTUBE), ("APP_USAGE", cal), ("CALENDAR", "Personal")])
        t = [x[3] for x in log if x[0] == "CALENDAR"][0]
        self.assertTrue(12000 <= t - T <= 15000)
        self.assertIsNone(r.S["foreground"])


if __name__ == "__main__":
    unittest.main()
