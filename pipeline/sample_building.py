"""Draw the building of one profile: the year the flat was completed, its storeys, the flat's floor and the distance to the
block opposite. Run before sample_ventilation_person.py.

  python3 pipeline/sample_building.py profiles/ID.json [--seed N] [--year Y]

Not the LLM's choice and not the persona's: drawn from the age of Seoul's apartments at the end of 2024 (Seoul city
statistics, reported by Chosun Ilbo): over 30 years 27.1%, 20-30 years 33.2% (60.3% over 20), under 10 years 19%, and so
10-20 years 20.7%. Uniform inside a class; the oldest class starts in 1983 [assume]. --year sets the year by hand.
The engine (smarthome_sim/house.py, building_envelope) takes the wall and window insulation, the glass and the air leakage from it.

Storeys (2026-12-27): highest floor of 3,164 large complexes in Seoul by completion (K-apt data, Sisa Journal e and Seoul
Economic Daily, December 2026): 13-24 / 25 and more storeys 80.2 / 6.2% up to 2000, 75.6 / 16.5% 2001-2010, 61.6 / 28.5% 2011-2020,
52.5 / 40.8% since 2021, the rest lower; uniform inside 5-12, 13-24, 25-35 [assume], complexes not weighted by their flats. Floor:
uniform [assume]; the engine loses heat through the roof on the top floor and to the basement on the first. spacing: distance to the block opposite /
its height, the least Seoul's ordinance allowed: 1.0, 0.8 for permits since 2009 (Choi & Do 2009: 1.0 in force, 0.8 on its way)
[assume: built at the least distance, both blocks of equal height]. The engine takes the sun's shade from them.
"""
import argparse
import json
import random

CLASSES = [(27.1, 1983, 1994), (33.2, 1995, 2004), (20.7, 2005, 2014), (19.0, 2015, 2024)]


STOREYS = [(2000, 80.2, 6.2), (2010, 75.6, 16.5), (2020, 61.6, 28.5), (9999, 52.5, 40.8)]  # completed up to, % 13-24, % 25+


def draw_floor(rnd, year):
    _, mid, high = [x for x in STOREYS if year <= x[0]][0]
    x = rnd.random() * 100
    lo, hi = (13, 24) if x < mid else (25, 35) if x < mid + high else (5, 12)
    n = rnd.randint(lo, hi)
    return dict(storeys=n, floor=rnd.randint(1, n), spacing=1.0 if year - 3 < 2009 else 0.8)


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
    year = o.year or draw(random.Random(seed * 47 + 401))
    prof["building"] = dict(completedYear=year, **draw_floor(random.Random(seed * 47 + 402), year),
                            source="year set by hand" if o.year else f"drawn, seed {seed}")
    with open(o.profile, "w", encoding="utf-8") as f:
        f.write(json.dumps(prof, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps(prof["building"]))


if __name__ == "__main__":
    main()
