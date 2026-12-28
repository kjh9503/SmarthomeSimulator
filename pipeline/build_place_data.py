"""Make the small place table (pipeline/input/seoul_places.csv.gz) from the open data files. Run only when the files change.

  python3 pipeline/build_place_data.py --shops F --flats F --jobs F --universities F --libraries F --parks F --mainparks F

Needs pandas, numpy, scipy, openpyxl. Files (Seoul, downloaded 2026-12-28), all free to reuse with the source named:
  shops         Small Enterprise and Market Service, shops with coordinates, Seoul 2026-09 (data.go.kr 15083033)
  flats         Seoul city, apartment complexes (data.seoul.go.kr OA-15818)
  jobs          Seoul city, establishments and workers per dong 2024 (data.seoul.go.kr DT201004C010014)
  universities  Ministry of Education (data.go.kr 15138981)      libraries  data.go.kr 15013109
  parks         data.go.kr 15012890 (Nowon-gu is missing)        mainparks  data.seoul.go.kr OA-394 (133 main parks)
No shop names are kept: kind, latitude, longitude, weight (households, workers), year (completion of the complex).

What a kind is made of is in shop_kinds(). Categories of the shop file that hold other things are filtered by name: 44% of
"supermarket" do not say what they are. Known to be incomplete: market, bank, post office, cinema, museum, church, electronics store
(found by building names only).

Also writes pipeline/input/commute_weights.json: for work and for campus one weight per 10-minute class, so that the one-way times
over all homes follow the 2023 survey (Seoul Institute): share of 0-10, 10-20, ... 80+ minutes. Times are our own subway [assume].
"""
import argparse, csv, gzip, json, os, sys
import numpy as np, pandas as pd
from scipy.spatial import cKDTree

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from sample_places import COMMUTE_SHARE, KM, commute_class_minutes

MART = r"이마트|홈플러스|롯데마트|코스트코|트레이더스"
SSM = r"홈플러스\s?익스프레스|이마트에브리데이|에브리데이리테일|롯데슈퍼|더프레시|더후레시|THE ?FRESH|하나로마트|GS수퍼|지에스수퍼"


def read(p):
    for e in ("utf-8-sig", "cp949"):
        try:
            return pd.read_csv(p, encoding=e, dtype=str, low_memory=False)
        except UnicodeDecodeError:
            pass
    raise SystemExit(f"cannot read {p}")


def in_seoul(d):
    return d[d.x.between(126.76, 127.19) & d.y.between(37.42, 37.71)]


def shop_kinds(s):
    n, b, c, a = s.n, s.b.fillna(""), s.c, s.a
    by_building = lambda rx, no="@", least=1: (lambda g: g[g.k >= least])(
        s[b.str.contains(rx) & ~b.str.contains(no)].groupby("a").agg(x=("x", "median"), y=("y", "median"), k=("x", "size")))
    # large marts: addresses with a mart's building name and 4 or more shops, or the mart itself in the list; one within 250 m
    q = b.str.contains(MART) & ~b.str.contains("이마트24|에브리|익스프레스|마이마트|하이마트|사옥")
    k = s[q].groupby("a").size(); at = set(k[k >= 4].index)
    at |= set(a[(c == "슈퍼마켓") & n.str.contains(f"^(?:{MART})") & ~n.str.contains("에브리|애브리|익스프레스|이마트24|노브랜드|타워|상품|사옥|즐거운")])
    marts = merge(s[a.isin(at)].groupby("a")[["x", "y"]].median(), .25)
    sup = c == "슈퍼마켓"; ssm = sup & n.str.contains(SSM, case=False)
    local = (sup & ~ssm & n.str.contains("마트|슈퍼|수퍼|마켓|상회|식자재|할인|청과|농산물")
             & ~n.str.contains("학교|매점|지에스25|GS25|씨유|세븐일레븐|이마트24|편의점|홈플러스|롯데마트") & ~a.isin(at))
    return {
        "large_mart": marts, "chain_supermarket": s[ssm], "local_supermarket": s[local],
        "convenience_store": s[c == "편의점"], "cafe": s[c == "카페"], "bakery": s[c == "빵/도넛"], "restaurant": s[c == "백반/한정식"],
        "bar": s[c.isin(["요리 주점", "생맥주 전문"])], "gym": s[c == "헬스장"], "hair_salon": s[c == "미용실"], "pharmacy": s[c == "약국"],
        "clinic": s[c == "내과/소아과 의원"], "dentist": s[c == "치과의원"], "gas_station": s[(c == "주유소") & n.str.contains("주유소")],
        "hospital": merge(s[(c == "종합병원") & n.str.contains("병원|의료원") & ~n.str.contains("요양")], .3),
        "swimming_pool": merge(s[(c == "수영장") & ~n.str.contains("어린이|키즈|아이")], .1), "hotel": s[c == "호텔/리조트"],
        "cinema": merge(s[n.str.contains("CGV|씨지브이|메가박스|롯데시네마") | b.str.contains("CGV|메가박스|롯데시네마")], .3),
        "department_store": merge(by_building("백화점", "주차", 20), .15),
        "mall": merge(by_building("아울렛|타임스퀘어|스타필드|아이파크몰|코엑스몰|롯데월드몰|IFC몰|디큐브|몰$", "@", 20), .15),
        "electronics_store": merge(s[(c == "가전제품 소매업") & n.str.contains("삼성스토어|삼성디지털프라자|베스트샵|베스트숍|하이마트|전자랜드")], .05),
        "market": by_building("시장", "도매|관리|시장길|약국", 10), "bank": by_building("은행", "은행나무|은행상가"),
        "post_office": by_building("우체국"), "place_of_worship": by_building("교회|성당", "문성당|삼성당|유성당"),
        "museum": by_building("박물관|미술관", "빌라|빌딩|어은"), "coworking": by_building("패스트파이브|위워크|스파크플러스"),
        "government_office": merge(by_building("구청$|종합행정타운"), .3)}


def merge(d, km):
    p = d[["x", "y"]].values * KM; keep = []
    for i in range(len(p)):
        if all(np.hypot(*(p[i] - p[j])) > km for j in keep):
            keep.append(i)
    return d.iloc[keep]


def class_weights(homes, J, w):
    """one weight per class so that the share of homes' trips in each class is the survey's"""
    d = np.hypot(homes[:, None, 0] - J[None, :, 0], homes[:, None, 1] - J[None, :, 1])
    k = np.vectorize(lambda m: min(8, int(m // 10)))(commute_class_minutes(d)); r = np.ones(9); t = np.array(COMMUTE_SHARE); t = t / t.sum()
    for _ in range(300):
        p = w * r[k]; p /= p.sum(1, keepdims=True); got = np.bincount(k.ravel(), p.ravel(), 9) / len(homes)
        r *= np.where(got > 0, t / np.maximum(got, 1e-12), 1); r /= r.max()
    return [float(f"{x:.4g}") for x in r], [round(float(x) * 100, 1) for x in got]


def main():
    ap = argparse.ArgumentParser()
    for k in ("shops", "flats", "jobs", "universities", "libraries", "parks", "mainparks"):
        ap.add_argument("--" + k, required=True)
    o = ap.parse_args(); T = {}; num = lambda v: pd.to_numeric(v, errors="coerce")
    s = read(o.shops).rename(columns={"상호명": "n", "상권업종소분류명": "c", "건물명": "b", "도로명주소": "a", "시군구명": "g", "행정동명": "dong"})
    s["x"], s["y"] = num(s["경도"]), num(s["위도"]); s = in_seoul(s)
    T.update(shop_kinds(s))
    f = read(o.flats); f["x"], f["y"], f["w"], f["year"] = num(f["좌표X"]), num(f["좌표Y"]), num(f["k-전체세대수"]), num(f["k-사용검사일-사용승인일"].str[:4])
    T["flat"] = f = in_seoul(f[(f.w > 0) & f.year.notna()])
    j = read(o.jobs).iloc[1:]; j.columns = list("abcdefghij"); j = j[j.c != "소계"]; j["w"] = num(j.e)
    dot = lambda v: v.str.replace("·", ".", regex=False).replace({"신설동": "용신동", "용두동": "용신동"})
    j = j.assign(k=j.b + j.c).join(s.assign(k=s.g + dot(s.dong)).groupby("k")[["x", "y"]].median(), on="k"); assert j.x.notna().all(), j[j.x.isna()]
    T["work"] = j
    u = pd.read_excel(o.universities, dtype=str); u["x"], u["y"] = num(u["경도"]), num(u["위도"])
    T["campus"] = in_seoul(u[(u["지역"] == "서울") & u["학제"].isin(["대학교", "전문대학"]) & (u["학교상태"] != "폐교") & ~u["학교명"].str.contains("KCUE")])
    l = read(o.libraries); l["x"], l["y"] = num(l["경도"]), num(l["위도"]); T["library"] = in_seoul(l[l["시도명"].str.contains("서울") & (l["도서관유형"] == "공공도서관")])
    p = read(o.parks); p["x"], p["y"], p["m2"] = num(p["경도"]), num(p["위도"]), num(p["공원면적"])
    q = (p["소재지지번주소"].fillna("") + p["소재지도로명주소"].fillna("")).str.contains("서울")
    p = in_seoul(p[q & ~p["공원구분"].isin(["어린이공원", "소공원", "묘지공원"]) & (p.m2 >= 10000)])  # to walk or run in [assume]
    m = read(o.mainparks); m["x"], m["y"] = num(m["X좌표(WGS84)"]), num(m["Y좌표(WGS84)"])
    T["park"] = merge(pd.concat([p[["x", "y"]], in_seoul(m)[["x", "y"]]]), .15)
    out = os.path.join(HERE, "input", "seoul_places.csv.gz")
    with gzip.GzipFile(out, "wb", mtime=0) as g:
        g.write(b"kind,lat,lng,weight,year\n")
        for k in sorted(T):
            d = T[k]; w = d["w"] if "w" in d else pd.Series("", d.index); y = d["year"] if "year" in d else pd.Series("", d.index)
            rows = sorted({(round(a, 5), round(b, 5), "" if e == "" else int(e), "" if z == "" else int(z)) for a, b, e, z in zip(d.y, d.x, w, y)})
            g.write("".join(f"{k},{a:.5f},{b:.5f},{e},{z}\n" for a, b, e, z in rows).encode()); print(f"{k:20s} {len(rows)}")
    r = np.random.default_rng(1); H = f[["x", "y"]].values[r.choice(len(f), 5000, p=(f.w / f.w.sum()).values)] * KM; W = {}
    for k in ("work", "campus"):
        d = T[k]; W[k], got = class_weights(H, d[["x", "y"]].values * KM, d.w.values if "w" in d else np.ones(len(d))); print(k, W[k], "shares", got)
    json.dump(dict(classMinutes=10, **W), open(os.path.join(HERE, "input", "commute_weights.json"), "w"), indent=1)


if __name__ == "__main__":
    main()
