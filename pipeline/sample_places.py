"""Give one person a home and their own places in Seoul (`places` in the profile). Run after sample_building.py.

  python3 pipeline/sample_places.py profiles/ID.json [--seed N]
  python3 pipeline/sample_places.py --all 100          -> pipeline/input/person_places.json for personas 001-100 (one complex each);
                                                          a persona in that file with the same seed and year gets its entry

Agreed 2026-12-28 (docs/agent_design_notes.md, section 12). Where things are is data (build_place_data.py); nothing is chosen by an LLM:
  home       an apartment complex, by its number of households, completed in the year of `building`
  office     a dong, by its workers times a weight per 10 minutes of travel, so that the times over all homes follow the 2023 Seoul survey
  campus     the same, every campus alike (no student numbers read) [assume]
  shopping   the kind of shop first (2026 food consumption survey, first choice), then the shop: the nearest one, but a large mart by
             exp(-km / 2.18), from the mean of 4.85 km by road in Suwon 2012; `grocery_store` is that shop. Online and market: the nearest
             neighbourhood supermarket stands in for `grocery_store`
  friend_home, parents_home   another flat in Seoul, by households [assume: no data]
  others     the nearest one of its kind [assume]
Not given (no data): subway_station, bus_stop, parking_lot, hiking_trail, river_park. Airport, station, stadium are the same for all.
"""
import argparse, csv, gzip, json, math, os, random

HERE = os.path.dirname(os.path.abspath(__file__))
KM = (math.cos(math.radians(37.55)) * 111.32, 110.95)  # km per degree of longitude and latitude in Seoul
COMMUTE_SHARE = [.6, 13.3, 21.3, 25.6, 18.0, 7.6, 9.0, 2.1, 2.4]  # % by 10 min, one way to work or school, Seoul 2023 (Seoul Institute)
MAIN_SHOP = {"local_supermarket": 33.0, "large_mart": 29.0, "online": 14.4, "chain_supermarket": 11.9, "market": 9.9}  # %, 2026 survey (KREI)
MART_KM = 2.18
NEAREST = ("bakery bank bar cafe cinema clinic convenience_store coworking dentist department_store electronics_store gas_station "
           "government_office gym hair_salon hospital hotel library mall market museum park pharmacy place_of_worship post_office "
           "restaurant swimming_pool").split()


def commute_class_minutes(km):
    """one way by our subway (phone.py: 18 min of walking and waiting, 30 km/h) or on foot, whichever is quicker; km straight"""
    a, b = 18 + km * 1.3 / 30 * 60, km * 1.3 / 4.8 * 60
    return a if isinstance(km, float) and a < b else b if isinstance(km, float) else a * (a < b) + b * (a >= b)


def table(cache={}):
    if not cache:
        with gzip.open(os.path.join(HERE, "input", "seoul_places.csv.gz"), "rt") as f:
            for r in csv.DictReader(f):
                cache.setdefault(r["kind"], []).append((float(r["lat"]), float(r["lng"]), int(r["weight"] or 1), int(r["year"] or 0)))
    return cache


def km(a, b):
    return math.hypot((a[1] - b[1]) * KM[0], (a[0] - b[0]) * KM[1])


def draw(seed, year, taken=()):
    T = table(); C = json.load(open(os.path.join(HERE, "input", "commute_weights.json")))
    R = lambda i: random.Random(seed * 47 + 500 + i)  # one stream per item: a new kind changes no other
    by = lambda i, rows, w: R(i).choices(rows, w)[0]
    gap = min(abs(f[3] - year) for f in T["flat"])
    flats = [f for f in T["flat"] if abs(f[3] - year) == gap and f[:2] not in taken]
    home = by(1, flats, [f[2] for f in flats]); at = {"home": home}
    for i, (kind, rows) in enumerate((("office", "work"), ("campus", "campus"))):
        at[kind] = by(2 + i, T[rows], [p[2] * C[rows][min(8, int(commute_class_minutes(km(home, p)) // 10))] for p in T[rows]])
    main = by(4, list(MAIN_SHOP), list(MAIN_SHOP.values()))
    near = lambda k: min(T[k], key=lambda p: km(home, p))
    if main == "large_mart":
        at["grocery_store"] = by(5, T[main], [math.exp(-km(home, p) / MART_KM) for p in T[main]])
    else:
        at["grocery_store"] = near(main if main.endswith("supermarket") else "local_supermarket")
    for i, k in enumerate(("friend_home", "parents_home")):
        at[k] = by(6 + i, T["flat"], [f[2] * (f != home) for f in T["flat"]])
    for k in NEAREST:
        at[k] = near(k)
    return dict(seed=seed, mainFoodShop=main, at={k: [v[0], v[1]] for k, v in at.items()},
                source="drawn from Seoul open data by pipeline/sample_places.py")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("profile", nargs="?")
    ap.add_argument("--seed", type=int)
    ap.add_argument("--all", type=int)
    o = ap.parse_args()
    if o.all:
        from sample_building import draw as draw_year
        out, taken = {}, set()  # no two people in one complex
        for i in range(1, o.all + 1):
            y = draw_year(random.Random(i * 47 + 401)); out[f"{i:03d}"] = p = dict(completedYear=y, **draw(i, y, taken)); taken.add(tuple(p["at"]["home"]))
        with open(os.path.join(HERE, "input", "person_places.json"), "w") as f:
            f.write("{\n" + ",\n".join(f' "{k}": {json.dumps(v)}' for k, v in out.items()) + "\n}\n")
        return print(len(out), "people")
    prof = json.load(open(o.profile, encoding="utf-8"))
    seed, year = o.seed if o.seed is not None else prof["simulation"]["seed"], prof["building"]["completedYear"]
    known = json.load(open(os.path.join(HERE, "input", "person_places.json"))).get(prof["personaId"]) or {}
    if known.get("seed") == seed and known["completedYear"] == year:
        p = {k: v for k, v in known.items() if k != "completedYear"}
    else:
        p = draw(seed, year)
    prof["places"] = p
    with open(o.profile, "w", encoding="utf-8") as f:
        f.write(json.dumps(prof, ensure_ascii=False, indent=2) + "\n")
    print(p["mainFoodShop"], {k: round(km(p["at"]["home"], v), 1) for k, v in p["at"].items() if k != "home"})


if __name__ == "__main__":
    main()
