"""compare the window combinations: per profile, per combination"""
import json, os, statistics as st, datetime as dt, collections
K = dt.timezone(dt.timedelta(hours=9))
SEAS = {"winter": (12, 1, 2), "summer": (6, 7, 8)}
def load(d):
    S = [json.loads(l) for l in open(f"{d}/samples.jsonl")]
    sm = json.load(open(f"{d}/summary.json"))
    o = collections.OrderedDict()
    mon = lambda s: dt.datetime.fromtimestamp(s["ms"] / 1000, K).month
    for name, ms in SEAS.items():
        ss = [s for s in S if mon(s) in ms]
        for r in ("kitchen", "utility_room", "living_room"):
            o[f"{name} {r} T"] = round(st.mean(s["r"][r]["t"] for s in ss), 1)
            o[f"{name} {r} RH"] = round(st.mean(s["r"][r]["h"] for s in ss), 1)
    cook = [s["kmax"] for s in S if s["stove"] == "on"]
    o["kitchen RH max while cooking (median of 10-min max)"] = round(st.median(cook), 1) if cook else "-"
    o["kitchen RH >= 80% share of cooking samples"] = f"{sum(x >= 80 for x in cook) / len(cook):.0%}" if cook else "-"
    o["utility max T (year)"] = round(max(s["r"]["utility_room"]["t"] for s in S), 1)
    o["utility min T (year)"] = round(min(s["r"]["utility_room"]["t"] for s in S), 1)
    o["utility RH >= 80% share (year)"] = f"{sum(s['r']['utility_room']['h'] >= 80 for s in S) / len(S):.0%}"
    o["cooling hours (all rooms)"] = round(sum(1 for s in S for v in s["r"].values() if v["cool"] == "cool") / 6)
    o["heating kWh"] = sm["heating"]["kWh"]
    w = sm["windows"]["openedByRoom"]; o["kitchen / utility window openings"] = f"{w.get('kitchen', 0)} / {w.get('utility_room', 0)}"
    return o
P = "/home/claude/work/combo"
for n in ("063", "test_office", "test_remote", "test_retiree"):
    C = [(c, f"{P}/c_{n}_{c}") for c in ("k1_u1", "k1_u0", "k0_u1", "k0_u0")]
    C = [(c, d) for c, d in C if os.path.exists(f"{d}/summary.json")]
    if not C: continue
    R = {c: load(d) for c, d in C}
    print(f"===== {n}   " + "  ".join(f"{c:>9}" for c, _ in C))
    for k in R[C[0][0]]:
        print(f"  {k:52s}" + "  ".join(f"{str(R[c][k]):>9}" for c, _ in C))
