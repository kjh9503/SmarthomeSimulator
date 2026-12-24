#!/usr/bin/env python3
"""Draw one person's ventilation habits from the weights the LLM chose for the persona and write them into the profile.

usage: python3 pipeline/sample_ventilation_person.py profiles/063.json [--seed N] [--out path]

The LLM writes `ventilationRanges` from the persona (agreed 2026-11-18: as for heating, the LLM sets weights that fit the
persona, this script draws within them, so that people differ):
  "ventilationRanges": {
    "hoursPerDay": {"none": 14, "under1": 46, "1to2": 26, "over2": 14},   hours a day the flat's ventilation unit runs
    "winter": {"run": 2, "off": 1}                     keeps it running in the heating season, or stops it then
  }
The default weights are the survey in the 2019 study for a ventilation manual for apartments (codil OTKCRK200484, read as
a search excerpt only; 300 people aged 20 and over): under 1 h 46%, 1-2 h 26%, not run 14%; "over2" is what is left. Earlier (2016) survey in the same
study: 41 / 23 / 22%. Other counts of households that use it at all are lower: 47.5% (2011 Gallup survey for Samsung C&T,
cited by Lee 2016, Air Cleaning Technology 29(1)). Reasons for not using it: electricity bill, noise, cold draught in
winter. Minutes inside a class are uniform; 10 min at least and 8 h at most [assume]. "winter" is the LLM's choice.
Until 2026-12-23 the choice was always / home / awake, which had no short use.
The engine (smarthome_sim/agent.py, ventilation_tick) runs the unit from the drawn habits; it writes no log lines.
"""
import argparse, json, random


# units are required for permits since 2006-02 (Rules on Building Equipment Standards); permit = completion - 3 years, as in
# smarthome_sim/house.py PERMIT_LAG_Y. Older flats have none; every newer one has one [assume: some ventilate naturally]
UNIT_FROM_COMPLETED = 2009
CLASS_MINUTES = {"under1": (10, 60), "1to2": (60, 120), "over2": (120, 480)}


def pick(rnd, weights):
    keys = [k for k, w in weights.items() if w > 0]
    x = rnd.random() * sum(weights[k] for k in keys)
    for k in keys:
        x -= weights[k]
        if x <= 0:
            return k
    return keys[-1]


def draw(rnd, R):
    c = pick(rnd, R["hoursPerDay"])
    if c == "none":
        return dict(uses=False)
    return dict(uses=True, minutesPerDay=round(rnd.uniform(*CLASS_MINUTES[c])), winter=pick(rnd, R["winter"]))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("profile")
    ap.add_argument("--seed", type=int)
    ap.add_argument("--out")
    o = ap.parse_args()
    prof = json.load(open(o.profile, encoding="utf-8"))
    R = prof["ventilationRanges"]
    seed = o.seed if o.seed is not None else prof["simulation"]["seed"]
    rnd = random.Random(seed * 41 + 307)
    h = draw(rnd, R)
    year = (prof.get("building") or {}).get("completedYear")
    if year and year < UNIT_FROM_COMPLETED:
        h = dict(uses=False, reason=f"no ventilation unit in a building of {year}")
    prof["ventilationHabits"] = h
    prof["ventilationPerson"] = dict(seed=seed, ranges=R, source="hours a day: 2019 survey (codil OTKCRK200484, excerpt), moved by the LLM for this persona if notes say so; winter: the LLM's choice")
    json.dump(prof, open(o.out or o.profile, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    open(o.out or o.profile, "a", encoding="utf-8").write("\n")
    print(json.dumps(prof["ventilationHabits"], ensure_ascii=False))


if __name__ == "__main__":
    main()
