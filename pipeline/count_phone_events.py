"""count_phone_events.py <folder with D1/ D2/ D3/> [out.txt]

Reads the EmoPhone archives (Harvard Dataverse, doi 10.7910/DVN/QGRVU8) on the computer they were downloaded to and writes only
group statistics: no participant ids, no single person's values, no message or notification text. The archives themselves are not to
be shared (Data Use Agreement). Python 3.8+, nothing to install. Column names are guessed from the authors' code; the first part of
the output lists the columns that were found so that a wrong guess can be seen."""
import bisect, collections, csv, io, math, os, sys, tarfile

csv.field_size_limit(10 ** 9)
FILES = ("NotificationEvent", "CallEvent", "MessageEvent")
DAY = 86400
MIN_PEOPLE = 10  # an app or value is listed only if at least this many people have it


def seconds(row):
    for k in ("timestamp", "Timestamp", "timeStamp"):
        if row.get(k):
            try:
                v = float(row[k])
            except ValueError:
                return None
            return v / 1000 if v > 1e11 else v
    return None


def rows(tar, member):
    return csv.DictReader(io.TextIOWrapper(tar.extractfile(member), encoding="utf-8", errors="replace", newline=""))


def pct(xs, p):
    xs = sorted(xs)
    i = (len(xs) - 1) * p
    a = int(i)
    return xs[a] + (xs[min(a + 1, len(xs) - 1)] - xs[a]) * (i - a)


def mean(xs):
    return sum(xs) / len(xs)


def sd(xs):
    m = mean(xs)
    return math.sqrt(sum((x - m) ** 2 for x in xs) / max(1, len(xs) - 1))


def spearman(a, b):
    def rank(v):
        s = sorted(v)
        return [(bisect.bisect_left(s, x) + bisect.bisect_right(s, x)) / 2 for x in v]
    a, b = rank(a), rank(b)
    d = sd(a) * sd(b)
    return sum((x - mean(a)) * (y - mean(b)) for x, y in zip(a, b)) / (len(a) - 1) / d if d else float("nan")


def streams(kind, row):
    """the streams an event is counted in"""
    up = lambda k: str(row.get(k) or "").upper()
    if kind == "NotificationEvent":
        t = up("type") or up("event") or up("eventType")
        if "REMOV" in t or "CANCEL" in t:
            return []
        pkg, cat = str(row.get("packageName") or ""), up("category")
        out = ["notification"]
        if pkg == "com.kakao.talk":
            out.append("notification KakaoTalk")
        if cat in ("MSG", "MESSAGE") or "MESSAGE" in cat:
            out.append("notification category message")
        return out
    if kind == "CallEvent":
        t = up("type") or up("callType")
        return ["call missed or rejected"] if "MISS" in t or "REJECT" in t else ["call answered"] if "INCOM" in t else ["call outgoing"] if "OUTGO" in t else ["call other"]
    t = up("messageBox")
    return ["sms received"] if "INBOX" in t else ["sms sent"] if "SENT" in t else ["sms other"]


def person(path, info):
    ev = collections.defaultdict(list)
    seen = set()
    with tarfile.open(path, "r:gz") as tar:
        for m in tar:
            kind = next((k for k in FILES if os.path.basename(m.name).startswith(k) and m.name.endswith(".csv")), None)
            if not kind:
                continue
            seen.add(kind)
            r = rows(tar, m)
            info["columns"][kind].update(r.fieldnames or [])
            vals = collections.defaultdict(set)
            last = {}
            for row in r:
                t = seconds(row)
                if t is None:
                    info["no time"][kind] += 1
                    continue
                for k in ("type", "category", "visibility", "callType", "messageBox", "messageClass", "packageName", "contactType"):
                    if row.get(k):
                        vals[k].add(row[k])
                for s in streams(kind, row):
                    ev[s].append(t)
                    key = (s, row.get("packageName"))
                    if s.startswith("notification") and not 0 <= t - last.get(key, -1e18) < 1:
                        ev[s + " (same app within 1 s counted once)"].append(t)
                    last[key] = t
            for k, vs in vals.items():
                for v in vs:
                    info["values"][kind + "." + k][v] += 1
    ts = ev.get("notification") or [t for v in ev.values() for t in v]
    if not ts:
        return None
    day = lambda t: int((t + 9 * 3600) // DAY)
    a, b = day(min(ts)) + 1, day(max(ts)) - 1  # the first and last day are not whole
    if b - a < 4:
        return None
    out = {}
    for s, v in ev.items():
        c = collections.Counter(day(t) for t in v)
        out[s] = dict(days=[c.get(d, 0) for d in range(a, b + 1)], first=a, times=sorted(t for t in v if a <= day(t) <= b))
    n = out.get("notification")
    keep = [i for i in range(b - a + 1) if not n or n["days"][i] > 0]  # a day without any notification: phone or logger off
    for o in out.values():
        o["days"] = [(o["first"] + i, o["days"][i]) for i in keep]
    return dict(streams=out, n=len(keep), dropped=b - a + 1 - len(keep), seen=seen)


def report(wave, people, w):
    names = sorted({s for p in people for s in p["streams"]})
    w(f"\n===== {wave}: {len(people)} people, whole days per person median {pct([p['n'] for p in people], .5):.0f}, days left out (no notification at all) "
      f"mean {mean([p['dropped'] for p in people]):.1f}")
    if len(people) < MIN_PEOPLE:
        w("too few people: nothing printed")
        return
    avg = {}
    for s in names:
        per, cv, we, hours, short, gaps = [], [], [], [], 0, 0
        for p in people:
            o = p["streams"].get(s)
            d = [x for _, x in o["days"]] if o else [0] * p["n"]
            per.append(mean(d))
            if o and mean(d) > 0:
                cv.append(sd(d) / mean(d))
                wk, en = [x for k, x in o["days"] if (k + 3) % 7 < 5], [x for k, x in o["days"] if (k + 3) % 7 >= 5]
                if wk and en and mean(wk) > 0:
                    we.append(mean(en) / mean(wk))
                h = collections.Counter(int((t + 9 * 3600) % DAY // 3600) for t in o["times"])
                if sum(h.values()):
                    hours.append([h[i] / sum(h.values()) for i in range(24)])
                g = [b - a for a, b in zip(o["times"], o["times"][1:])]
                gaps += len(g)
                short += sum(x <= 10 for x in g)
        avg[s] = per
        w(f"\n-- {s}\n   people with none: {100 * sum(x == 0 for x in per) / len(per):.0f} %")
        w("   per day, between people: " + "  ".join(f"p{int(q * 100)} {pct(per, q):.2f}" for q in (.1, .25, .5, .75, .9)) + f"  mean {mean(per):.2f}  SD {sd(per):.2f}")
        if len(cv) >= MIN_PEOPLE:
            w(f"   day to day within a person, SD / mean: p25 {pct(cv, .25):.2f}  p50 {pct(cv, .5):.2f}  p75 {pct(cv, .75):.2f}")
        if len(we) >= MIN_PEOPLE:
            w(f"   weekend day / weekday, median person: {pct(we, .5):.2f}")
        if len(hours) >= MIN_PEOPLE:
            w("   share by hour 0-23, %: " + " ".join(f"{100 * mean([h[i] for h in hours]):.1f}" for i in range(24)))
        if gaps:
            w(f"   within 10 s of the one before: {100 * short / gaps:.0f} %")
    main = [s for s in names if "(same app" not in s and "other" not in s]
    w("\n-- rank correlation between people")
    for i, a in enumerate(main):
        for b in main[i + 1:]:
            w(f"   {a} / {b}: {spearman(avg[a], avg[b]):.2f}")


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    root, lines = sys.argv[1], []

    def w(s):
        print(s)
        lines.append(s)
    info = dict(columns=collections.defaultdict(set), values=collections.defaultdict(collections.Counter), **{"no time": collections.Counter()})
    waves = collections.defaultdict(list)
    for d, _, fs in sorted(os.walk(root)):
        for f in sorted(fs):
            if f.endswith(".tar.gz") and "Sensor" in f:
                print("reading", len(waves[f.split("_")[0]]) + 1, end="\r", file=sys.stderr)
                try:
                    p = person(os.path.join(d, f), info)
                except (tarfile.TarError, EOFError, OSError) as e:
                    print("skipped one archive:", type(e).__name__, file=sys.stderr)
                    continue
                if p:
                    waves[f.split("_")[0]].append(p)
    if not waves:
        sys.exit("no *_Sensor_*.tar.gz found under " + root)
    w("columns found")
    for k in FILES:
        w(f"   {k}: {', '.join(sorted(info['columns'][k])) or 'FILE NOT FOUND'}; rows without a time: {info['no time'][k]}")
    w(f"values (number of people), only those of {MIN_PEOPLE} people or more")
    for k, c in sorted(info["values"].items()):
        w(f"   {k}: " + ", ".join(f"{v} {n}" for v, n in c.most_common(40) if n >= MIN_PEOPLE))
    for k in sorted(waves):
        report(k, waves[k], w)
    out = sys.argv[2] if len(sys.argv) > 2 else "phone_event_counts.txt"
    with open(out, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    print("\nwritten:", out)


if __name__ == "__main__":
    main()
