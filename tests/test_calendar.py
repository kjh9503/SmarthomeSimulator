"""The phone's calendar: dates, repeating events, events that come in by themselves, conditions. Run: python3 tests/test_calendar.py"""
import copy
import json
import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from smarthome_sim import Simulator
from smarthome_sim.agent import AgentRunner
from smarthome_sim.timeutil import iso_local, local_ms, MIN_MS

D = lambda d, h=0, m=0: local_ms(2026, 0, d, h, m)  # January 2026; the 5th is a Monday


def phone(day=5):
    s = Simulator("2room-A", D(day), seed=1)
    log = []
    s.phone.on_emit = lambda e: log.append(e) if e["type"] == "CALENDAR" else None
    return s, s.phone, log


def run(s, to):
    while s.clock.now() < to if callable(getattr(s.clock, "now", None)) else s.phone.now() < to:
        s.clock.set_to(s.phone.now() // MIN_MS * MIN_MS + MIN_MS)
        s.tick()


def lines(log, action):
    return [(e["payload"]["eventId"], iso_local(e["payload"]["begin"])[5:16]) for e in log if e["payload"]["action"] == action]


class Phone(unittest.TestCase):
    def test_repeating_event(self):
        """one ADD, then a REMINDER with the same eventId at every start, on its days only"""
        s, p, log = phone(9)  # a Friday
        p.calendar_add("Standup", D(9, 10), D(9, 10, 15), repeat=dict(days="weekdays"))
        run(s, D(13))
        self.assertEqual(lines(log, "ADD"), [(1, "01-09T10:00")])
        self.assertEqual(lines(log, "REMINDER"), [(1, "01-09T10:00"), (1, "01-12T10:00")])
        self.assertTrue(all(e["timestamp"] == e["payload"]["begin"] for e in log if e["payload"]["action"] == "REMINDER"))

    def test_one_occurrence_moved_and_one_deleted(self):
        s, p, log = phone()
        p.calendar_add("Yoga", D(5, 19), D(5, 20), repeat=dict(days=["mon", "wed", "fri"]))
        p.calendar_update(1, dict(begin=D(8, 18), end=D(8, 19)), occurrence=D(7, 19))  # Wednesday's goes to Thursday
        p.calendar_delete(1, occurrence=D(9, 19))
        run(s, D(13))
        self.assertEqual(lines(log, "REMINDER"), [(1, "01-05T19:00"), (1, "01-08T18:00"), (1, "01-12T19:00")])
        self.assertEqual(lines(log, "UPDATE") + lines(log, "DELETE"), [(1, "01-08T18:00"), (1, "01-09T19:00")])

    def test_single_event_as_before(self):
        s, p, log = phone()
        p.calendar_add("Dentist", D(6, 14), D(6, 15), "Gangnam")
        p.calendar_update(1, dict(begin=D(6, 15), end=D(6, 16)))
        run(s, D(7))
        self.assertEqual([e["payload"]["action"] for e in log], ["ADD", "UPDATE", "REMINDER"])
        self.assertEqual(log[1]["payload"]["previous"], dict(begin=D(6, 14), end=D(6, 15)))
        self.assertEqual(set(log[2]["payload"]), {"eventId", "action", "title", "begin", "end", "allDay", "location", "calendar"})


class Holidays(unittest.TestCase):
    """office worker, 13-20 February 2026: Seollal is Monday 16 to Wednesday 18"""
    def off(self, **more):
        with open(os.path.join(ROOT, "profiles", "test_office.json"), encoding="utf-8") as f:
            P = json.load(f)
        P["simulation"].update(startDate="2026-02-13", days=8)
        P["calendar"] = [dict(title="Work shift", calendar="Work", start="09:00", durationMinutes=540, days="weekdays"),
                         dict(title="Vitamins", start="21:00", durationMinutes=5, days="all")]
        P.update(more)
        with tempfile.TemporaryDirectory() as d:
            r = AgentRunner(P, d, log=lambda *a: None)
            s = r.run()
            with open(os.path.join(d, "phone_log.jsonl"), encoding="utf-8") as f:
                cal = [e for e in map(json.loads, f) if e["type"] == "CALENDAR"]
        n = lambda w: sum(e["title"] == w for e in cal)
        self.assertEqual({e["source"] for e in cal}, {"Work", "Personal"})  # the holidays themselves give no line
        return s["behaviours"]["r_to_office"]["followed"], n("Work shift"), n("Vitamins"), r

    def test_day_off(self):
        went, shifts, vitamins, r = self.off()
        self.assertEqual((went, shifts, vitamins), (3, 3, 8))  # Friday, Thursday, Friday
        d = lambda x: local_ms(2026, 1, x, 12)
        self.assertEqual([r.day_ok("weekdays", d(x)) for x in (16, 19)], [False, True])
        self.assertEqual([r.day_ok("weekends", d(x)) for x in (16, 19)], [True, False])
        self.assertTrue(r.day_ok(["mon"], d(16)))
        c = lambda **k: r.calendar_cond(dict(kind="calendar", **k), d(17))
        self.assertTrue(c(relation="today", titleContains="Seollal"))
        self.assertTrue(c(relation="first_tomorrow_from", time="20:00"))  # the holiday is not "tomorrow's first event"

    def test_works_on_holidays(self):
        self.assertEqual(self.off(worksOnHolidays=True)[:3], (6, 6, 8))


class Agent(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with open(os.path.join(ROOT, "profiles", "test_office.json"), encoding="utf-8") as f:
            P = copy.deepcopy(json.load(f))
        P["simulation"].update(startDate="2026-01-05", days=14)
        P["calendar"] = [
            dict(title="Work", calendar="Work", location="Office", start="09:00", durationMinutes=540, days="weekdays"),
            dict(title="Client meeting", calendar="Work", location="Video call", start="14:00", durationMinutes=60, date="2026-01-14", arrives="2026-01-08T11:20"),
            dict(title="Family dinner (6 guests)", start="18:30", durationMinutes=120, date="2026-01-10"),
            dict(title="Night train", start="23:30", durationMinutes=180, date="2026-01-16")]
        rule = lambda i, trig, conds, acts: dict(id=i, kind="routine", description=i, trigger=trig, conditions=conds, actions=acts, probability=1, maxPerDay=1)
        P["behaviours"] += [
            rule("t_add", dict(kind="time_window", window={"from": "12:30", "to": "12:40"}, days=["wed"]),
                 [dict(kind="phone_state", field="asleep", op="==", value=False)],
                 [dict(do="phone.calendarAdd", args=dict(title="Hair salon", durationMinutes=60, begin=dict(weekday="tue", weeks=1, at="19:30")))]),
            rule("t_shift", dict(kind="time_window", window={"from": "07:00", "to": "08:00"}),
                 [dict(kind="calendar", titleContains="Work", relation="starts_before", time="09:00")],
                 [dict(do="phone.openApp", args=dict(package="com.google.android.apps.maps"))])]
        cls.dir = tempfile.TemporaryDirectory()
        cls.r = AgentRunner(P, cls.dir.name, log=lambda *a: None)
        cls.summary = cls.r.run()
        with open(os.path.join(cls.dir.name, "phone_log.jsonl"), encoding="utf-8") as f:
            cls.log = [json.loads(x) for x in f]
        cls.cal = [e for e in cls.log if e["type"] == "CALENDAR"]

    def test_log(self):
        of = lambda a, w: [iso_local(e["payload"]["begin"])[5:16] for e in self.cal if e["payload"]["action"] == a and w in e["title"]]
        self.assertEqual(of("ADD", "Work"), [])  # was there before the log began
        self.assertEqual(len(of("REMINDER", "Work")), 10)
        self.assertEqual(of("REMINDER", "Client"), ["01-14T14:00"])
        self.assertEqual(of("ADD", "Hair"), ["01-13T19:30", "01-20T19:30"])  # "Tuesday next week", said on two Wednesdays
        self.assertEqual(of("REMINDER", "Hair"), ["01-13T19:30"])

    def test_who_added_it(self):
        """a typed event has the calendar app opened for it just before, one that comes in by itself has not. (Which app is in front at
        the very second is not asked here: another rule's phone use can close the app under the person's hands, open task 30.)"""
        opened, seen = None, {}
        for e in self.log:
            if e["type"] == "APP_USAGE" and e["source"] == "com.samsung.android.calendar" and e["text"] == "FOREGROUND":
                opened = e["timestamp"]
            if e["type"] == "CALENDAR" and e["payload"]["action"] == "ADD":
                seen.setdefault(e["title"], set()).add(opened is not None and e["timestamp"] - opened < 10 * 60000)
                if e["title"] == "Client meeting":
                    self.assertEqual(iso_local(e["timestamp"])[5:16], "01-08T11:20")
        self.assertEqual(seen, {"Client meeting": {False}, "Hair salon": {True}})

    def test_conditions(self):
        c = lambda t, rel, **k: self.r.calendar_cond(dict(kind="calendar", relation=rel, **k), t)
        self.assertTrue(c(D(14, 13, 30), "starts_within", minutes=30, titleContains="meeting"))
        self.assertFalse(c(D(14, 13, 29), "starts_within", minutes=30, titleContains="meeting"))
        self.assertTrue(c(D(14, 13, 29), "starts_within", minutes=30, titleContains="meeting", negate=True))
        self.assertTrue(c(D(16, 20), "starts_within", minutes=240, titleContains="train"))
        self.assertTrue(c(D(17, 1), "ongoing", titleContains="train"))  # past midnight
        self.assertFalse(c(D(17, 2, 30), "ongoing", titleContains="train"))
        self.assertTrue(c(D(14, 14, 10), "ongoing", titleContains=["vendor", "client"], locationContains="video"))
        self.assertFalse(c(D(14, 14, 10), "ongoing", titleContains="client", locationContains="room"))
        self.assertTrue(c(D(10, 17, 45), "starts_within", minutes=60, titleContains="dinner", numberInTitle=dict(op=">=", value=4)))
        self.assertFalse(c(D(10, 17, 45), "starts_within", minutes=60, titleContains="dinner", numberInTitle=dict(op="<", value=4)))
        self.assertTrue(c(D(10, 18, 45), "ongoing", titleContains="dinner", lengthMinutes=dict(op=">=", value=120)))
        self.assertTrue(c(D(6, 21), "first_tomorrow_from", time="09:00"))
        self.assertTrue(c(D(6, 21), "first_tomorrow_before", time="09:30"))
        self.assertFalse(c(D(10, 21), "first_tomorrow_before", time="09:00") or c(D(10, 21), "first_tomorrow_from", time="09:00"))  # an empty Sunday
        self.assertTrue(c(D(11, 12), "none_today"))

    def test_rule_uses_it(self):
        """the rule on the 9 o'clock shift runs on the ten working days only"""
        self.assertEqual(self.summary["behaviours"]["t_shift"]["followed"], 10)

    def test_dates(self):
        at = lambda w: iso_local(self.r.event_time(w, D(30, 10)))[:16]  # Friday 30 January
        self.assertEqual(at("15:00"), "2026-01-30T15:00")
        self.assertEqual(at(dict(inDays=3, at="10:30")), "2026-02-02T10:30")
        self.assertEqual(at(dict(weekday="tue", weeks=1, at="10:30")), "2026-02-03T10:30")
        self.assertEqual(at(dict(date="2026-03-02", at="09:00")), "2026-03-02T09:00")

    @classmethod
    def tearDownClass(cls):
        cls.dir.cleanup()


if __name__ == "__main__":
    unittest.main()
