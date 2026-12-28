"""What reaches the phone from outside: messenger and app notifications, texts, calls, rain notices (agreed 2026-12-28).

It is part of the world, like the weather: it does not know what the person is doing, and it has its own random numbers, so the
person's own choices do not change when it is switched on or off. What the person does with it (answer a call or not) is in agent.py.
All amounts are read from a settings file (incoming_events.json). Off unless a settings file is given."""
import json
import math
import os
import random

from .holidays import DAYS as HOLIDAYS
from .timeutil import MIN_MS, day_index
from .weather import day_weather, weather_state_at

DAY_MS = 24 * 60 * MIN_MS
DEFAULT_SETTINGS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "incoming_events.json")
KINDS = ("notification", "sms", "call")


def load_settings(path=None):
    s = json.load(open(path or DEFAULT_SETTINGS, encoding="utf-8"))
    for name, x in s["streams"].items():
        if x["kind"] not in KINDS:
            raise ValueError(f"{name}: kind must be one of {KINDS}")
        if len(x["hourShare"]) != 24 or min(x["hourShare"]) < 0 or not sum(x["hourShare"]):
            raise ValueError(f"{name}: hourShare needs 24 shares")
        if x["perDay"]["median"] < 0 or x["perDay"]["sigma"] < 0 or x["burst"]["mean"] < 1:
            raise ValueError(f"{name}: perDay and burst out of range")
    if not 0 <= s["sharedBetweenStreams"] <= 1:
        raise ValueError("sharedBetweenStreams must be 0..1")
    return s


def poisson(r, mean):
    if mean > 50:  # normal approximation
        return max(0, int(round(mean + math.sqrt(mean) * r.gauss(0, 1))))
    k, p, lim = 0, r.random(), math.exp(-mean)
    while p > lim:
        k += 1
        p *= r.random()
    return k


class Incoming:
    def __init__(self, settings, seed, installed):
        self.s, self.seed, self.installed = settings, seed, set(installed)
        r = random.Random(f"incoming-person-{seed}")
        shared, w = r.gauss(0, 1), settings["sharedBetweenStreams"]
        self.rate = {}  # this person's mean per day of each stream: lognormal between people, streams of one person correlated
        for name, x in settings["streams"].items():
            z = math.sqrt(w) * shared + math.sqrt(1 - w) * r.gauss(0, 1)
            self.rate[name] = min(x["perDay"]["max"], x["perDay"]["median"] * math.exp(x["perDay"]["sigma"] * z))
        self._days = {}

    def day(self, start):
        """[(time ms, kind, details)] of the local day starting at start, in time order"""
        if start not in self._days:
            for k in [k for k in self._days if k < start - DAY_MS]:
                del self._days[k]
            self._days[start] = self._make(start)
        return self._days[start]

    def between(self, a, b, day_start):
        return [x for d in (day_start - DAY_MS, day_start) for x in self.day(d) if a <= x[0] < b]

    def _make(self, start):
        out = []
        for name, x in self.s["streams"].items():
            r = random.Random(f"incoming-{self.seed}-{name}-{start}")
            sd = x["daySigma"]
            weekend = ((start + 9 * 3600000) // DAY_MS + 3) % 7 >= 5 or day_index(start) in HOLIDAYS
            mean = self.rate[name] * math.exp(sd * r.gauss(0, 1) - sd * sd / 2) * (x["weekendFactor"] if weekend else 1)
            for _ in range(poisson(r, mean / x["burst"]["mean"])):
                h = r.choices(range(24), x["hourShare"])[0]
                t = start + h * 3600000 + r.randrange(3600) * 1000
                d = self._details(x, r)
                if d is None:
                    continue
                out.append((t, x["kind"], d))
                while r.random() < 1 - 1 / x["burst"]["mean"]:  # the rest of a burst comes from the same sender
                    t += max(1, int(x["burst"]["gapSeconds"]["median"] * math.exp(x["burst"]["gapSeconds"]["sigma"] * r.gauss(0, 1)))) * 1000
                    out.append((t, x["kind"], dict(d, text=r.choice(x["texts"])) if x.get("texts") else d))
        out += self._rain(start)
        return sorted(out, key=lambda e: e[0])

    def _details(self, x, r):
        if x["kind"] != "notification":
            return {}
        apps = {p: a for p, a in x["packages"].items() if p in self.installed}
        if not apps:
            return None
        p = r.choices(list(apps), [a["weight"] for a in apps.values()])[0]
        return dict(package=p, title=r.choice(apps[p]["titles"]), text=r.choice(x["texts"]), category=x["category"])

    def _rain(self, start):
        """a notice of the weather app some minutes before rain or snow begins in the simulator's own weather. It is always
        right, and there is one for every spell that begins after a dry gap."""
        c, out = self.s.get("rainNotice"), []
        if not c or not c["use"] or c["package"] not in self.installed:
            return out
        for d in (start, start + DAY_MS):  # rain soon after midnight is announced the evening before
            r = random.Random(f"incoming-{self.seed}-rain-{d}")
            for a, _, _ in sorted(day_weather((d + 9 * 3600000) // DAY_MS)["spells"]):
                begin = -(-(d + int(a * 3600000)) // MIN_MS) * MIN_MS
                lead = r.uniform(c["leadMinutes"]["min"], c["leadMinutes"]["max"])
                kind = weather_state_at(begin)
                if kind not in c["texts"] or any(weather_state_at(begin - k * 10 * MIN_MS) in ("rain", "snow") for k in range(1, int(c["dryGapMinutes"] / 10) + 1)):
                    continue
                t = (begin - int(lead * MIN_MS)) // 1000 * 1000
                if start <= t < start + DAY_MS:
                    out.append((t, "notification", dict(package=c["package"], title=c["title"], text=c["texts"][kind], category=c["category"])))
        return out
