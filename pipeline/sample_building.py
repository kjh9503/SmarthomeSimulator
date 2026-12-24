"""Draw the building of one profile: the year the flat was completed. Run before sample_ventilation_person.py.

  python3 pipeline/sample_building.py profiles/ID.json [--seed N] [--year Y]

Not the LLM's choice and not the persona's: drawn from the age of Seoul's apartments at the end of 2024 (Seoul city
statistics, reported by Chosun Ilbo): over 30 years 27.1%, 20-30 years 33.2% (60.3% over 20), under 10 years 19%, and so
10-20 years 20.7%. Uniform inside a class; the oldest class starts in 1983 [assume]. --year sets the year by hand.
The engine (smarthome_sim/house.py, building_envelope) takes the wall and window insulation and the air leakage from it.
"""
import argparse
import json
import random

CLASSES = [(27.1, 1983, 1994), (33.2, 1995, 2004), (20.7, 2005, 2014), (19.0, 2015, 2024)]


def draw(rnd):
    x = rnd.random() * sum(c[0] for c in CLASSES)
    for w, a, b in CLASSES:
        x -= w
        if x <= 0:
            break
    return a + int(rnd.random() * (b - a + 1))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("profile")
    ap.add_argument("--seed", type=int)
    ap.add_argument("--year", type=int)
    o = ap.parse_args()
    prof = json.load(open(o.profile, encoding="utf-8"))
    seed = o.seed if o.seed is not None else prof["simulation"]["seed"]
    prof["building"] = dict(completedYear=o.year or draw(random.Random(seed * 47 + 401)), source="set by hand" if o.year else f"drawn, seed {seed}")
    with open(o.profile, "w", encoding="utf-8") as f:
        f.write(json.dumps(prof, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps(prof["building"]))


if __name__ == "__main__":
    main()
