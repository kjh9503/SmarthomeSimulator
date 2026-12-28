"""Calls, texts and notifications from outside (smarthome_sim/incoming.py; what the person does with them: agent.py)."""
import copy
import json
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from smarthome_sim.agent import AgentRunner
from smarthome_sim.incoming import DEFAULT_SETTINGS, Incoming, load_settings
from smarthome_sim.timeutil import MIN_MS, local_ms
from smarthome_sim.weather import weather_state_at


def profile():
    with open(os.path.join(os.path.dirname(HERE), "profiles", "063.json"), encoding="utf-8") as f:
        return json.load(f)


def settings(calls=25, answer=1.0):
    s = load_settings(DEFAULT_SETTINGS)
    s["streams"]["call"]["perDay"].update(median=calls, sigma=0)
    s["answering"]["answer"] = answer
    return s


def run(prof, days, incoming):
    d = tempfile.mkdtemp()
    AgentRunner(prof, d, days=days, incoming=incoming, log=lambda *a: None).run()
    out = {}
    for f in ("phone_log.jsonl", "ground_truth.jsonl"):
        with open(os.path.join(d, f), encoding="utf-8") as h:
            out[f] = h.read()
    with open(os.path.join(d, "summary.json"), encoding="utf-8") as h:
        out["summary"] = json.load(h)
    return out


class TestSource(unittest.TestCase):
    def test_same_seed_same_events_and_order(self):
        t = local_ms(2026, 0, 5)
        a, b = (Incoming(settings(), 7, ["com.kakao.talk"]).day(t) for _ in range(2))
        self.assertEqual(a, b)
        self.assertEqual([x[0] for x in a], sorted(x[0] for x in a))

    def test_only_installed_apps(self):
        got = {d["package"] for k in range(60) for _, kind, d in Incoming(settings(), 7, ["com.kakao.talk"]).day(local_ms(2026, 0, 1 + k)) if kind == "notification"}
        self.assertEqual(got, {"com.kakao.talk"})

    def test_rain_notice_comes_before_rain(self):
        inc, n = Incoming(settings(), 7, ["com.sec.android.daemonapp"]), 0
        for k in range(365):
            for t, kind, d in inc.day(local_ms(2026, 0, 1 + k)):
                if kind != "notification":
                    continue
                n += 1
                wet = [m for m in range(0, 62) if weather_state_at(t + m * MIN_MS) in ("rain", "snow")]
                self.assertTrue(wet and wet[0] >= 9, (t, wet[:2]))
        self.assertGreater(n, 50)


class TestPerson(unittest.TestCase):
    def test_off_writes_nothing_from_outside(self):
        out = run(profile(), 3, None)
        self.assertNotIn("RINGING", out["phone_log.jsonl"])
        self.assertNotIn("incoming", out["summary"])

    def test_call_lines(self):
        """ringing -> in call -> ended, or ringing -> ended; everything that can be answered is (answer = 1)"""
        out = run(profile(), 10, settings())
        states = [json.loads(l)["payload"]["state"] for l in out["phone_log.jsonl"].splitlines() if '"TELEPHONY"' in l and '"CALL"' in l]
        self.assertIn("RINGING", states)
        for a, b in zip(["IDLE"] + states, states):
            self.assertIn(b, dict(IDLE=("RINGING", "OFFHOOK"), RINGING=("OFFHOOK", "IDLE"), OFFHOOK=("IDLE",))[a])
        c = out["summary"]["incoming"]["calls"]
        self.assertEqual(c["rang"], c["answered"] + sum(c["notAnswered"].values()))
        self.assertNotIn("did not pick up", c["notAnswered"])

    def runner(self):
        r = AgentRunner(profile(), tempfile.mkdtemp(), days=1, incoming=settings(), log=lambda *a: None)
        r.S.update(place="home", room="bathroom", asleep=False, trip=None)
        return r

    def test_who_cannot_answer(self):
        r = self.runner()
        self.assertIsNone(r.cannot_answer())
        r.sim.house.env.shower = ("bathroom", r.now() + 5 * MIN_MS)
        self.assertEqual(r.cannot_answer(), "shower")
        r.S["room"] = "living_room"
        self.assertIsNone(r.cannot_answer())
        r.S["asleep"] = True
        self.assertEqual(r.cannot_answer(), "asleep")
        r.S["asleep"] = False
        r.S["trip"] = dict(i=0, legs=[dict(drives=True)], start=0, end=1, a=(0, 0), b=(0, 0))
        self.assertEqual(r.cannot_answer(), "driving")

    def test_person_reacts_after_the_notification(self):
        """a rule on the rain notice runs, and never before the notice was there"""
        p = copy.deepcopy(profile())
        p["behaviours"].append(dict(id="t_rain", kind="pattern", description="test", probability=1, maxPerDay=9,
                                    trigger=dict(kind="event", event=dict(source="phone", type="NOTIFICATION", eventSource="com.sec.android.daemonapp", textContains="expected")),
                                    actions=[dict(do="phone.appNotice", args=dict(package="com.samsung.android.app.reminder", title="Reminder", text="Umbrella"))]))
        out = run(p, 60, settings(calls=2))
        notices = [json.loads(l)["timestamp"] for l in out["phone_log.jsonl"].splitlines() if "expected soon" in l]
        runs = [json.loads(l) for l in out["ground_truth.jsonl"].splitlines() if '"t_rain"' in l]
        self.assertGreater(len(notices), 3)
        self.assertEqual(len(runs), len(notices))
        done = [json.loads(l)["timestamp"] for l in out["phone_log.jsonl"].splitlines() if '"Umbrella"' in l]
        self.assertTrue(done)
        for t in done:
            self.assertTrue(any(n < t for n in notices))
            self.assertGreater(t, max(n for n in notices if n < t))


if __name__ == "__main__":
    unittest.main()
