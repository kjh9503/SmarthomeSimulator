"""Draw the building of one profile: the year the flat was completed, its storeys, the flat's floor and the distance to the
block opposite. Run before sample_ventilation_person.py.

  python3 pipeline/sample_building.py profiles/ID.json [--seed N] [--year Y]

Not the LLM's choice and not the persona's. Year (2026-12-31, the user's decision): 2020-2025, because a home in which everything is
connected is a new one; drawn by the households of Seoul's apartment complexes completed in each of those years (input/seoul_places.csv.gz).
Before: 1983-2024 by the age of all of Seoul's apartments. --year sets the year by hand, 2020 or later.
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

YEARS = range(2020, 2026)  # the runs start on 2026-01-01


STOREYS = [(2000, 80.2, 6.2), (2010, 75.6, 16.5), (2020, 61.6, 28.5), (9999, 52.5, 40.8)]  # completed up to, % 13-24, % 25+


def draw_floor(rnd, year):
    _, mid, high = [x for x in STOREYS if year <= x[0]][0]
    x = rnd.random() * 100
    lo, hi = (13, 24) if x < mid else (25, 35) if x < mid + high else (5, 12)
    n = rnd.randint(lo, hi)
    return dict(storeys=n, floor=rnd.randint(1, n), spacing=1.0 if year - 3 < 2009 else 0.8)


def draw(rnd):
    from sample_places import table
    return rnd.choices(YEARS, [sum(f[2] for f in table()["flat"] if f[3] == y) for y in YEARS])[0]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("profile")
    ap.add_argument("--seed", type=int)
    ap.add_argument("--year", type=int)
    o = ap.parse_args()
    if o.year and o.year < YEARS[0]:
        ap.error(f"homes are completed in {YEARS[0]} or later")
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
