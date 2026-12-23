#!/usr/bin/env python3
"""Copy the apps of vocabulary_extra.json (extraApps) into vocabulary.json; everything else in it stays.

usage: python3 extract_vocabulary.py                      after apply_rewrites.py added new apps
       python3 extract_vocabulary.py --from-browser [../browser/smarthome-sim.html]

--from-browser is the old full rebuild. Do not use it while the browser simulator is on hold (2026-12-23): it would bring
back the noise sensor and the laundry room and lose utility_room, the bedroom curtains and later hand edits. The device
names now live in smarthome_sim/data/device_spec.jsonl; change vocabulary.json by hand together with it.
Needs node. Takes the simulator's script up to its storage/UI part, appends tools_vocab_tail.js (which reads the
simulator's own tables: SPEC, HOUSE_TYPES, PLACES, TRAVEL_MODES, APPS, ...), then merges vocabulary_extra.json
(person actions, extra apps, phone signals, room roles: written by hand).
"""
import json, os, re, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
if "--from-browser" not in sys.argv:
    p = os.path.join(HERE, "vocabulary.json")
    s = open(p, encoding="utf-8").read()
    old = json.loads(s)
    apps = json.load(open(os.path.join(HERE, "vocabulary_extra.json"), encoding="utf-8"))["extraApps"]
    i = s.index("{", s.index('\n "extraApps": '))
    _, n = json.JSONDecoder().raw_decode(s[i:])
    s = s[:i] + json.dumps(apps, indent=1, ensure_ascii=False).replace("\n", "\n ") + s[i + n:]
    assert json.loads(s) == {**old, "extraApps": apps}
    open(p, "w", encoding="utf-8").write(s)
    print("vocabulary.json: extraApps", len(old["extraApps"]), "->", len(apps))
    sys.exit()
sys.argv.remove("--from-browser")
html = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "..", "browser", "smarthome-sim.html")
js = re.search(r"<script>(.*)</script>", open(html, encoding="utf-8").read(), re.S).group(1)
core = js[:js.index("/* ===== Storage")]
tail = open(os.path.join(HERE, "tools_vocab_tail.js"), encoding="utf-8").read()
with tempfile.TemporaryDirectory() as d:
    src, out = os.path.join(d, "v.js"), os.path.join(d, "v.json")
    open(src, "w", encoding="utf-8").write(core + "\n" + tail)
    subprocess.run(["node", src, out], check=True, env={**os.environ, "TZ": "Asia/Seoul"})
    v = json.load(open(out, encoding="utf-8"))
extra = json.load(open(os.path.join(HERE, "vocabulary_extra.json"), encoding="utf-8"))
for ht in v["houseTypes"].values(): ht.pop("devices", None)
v["houseTypes"]["_deviceIds"] = extra.pop("houseTypes._deviceIds")
v.update(extra)
json.dump(v, open(os.path.join(HERE, "vocabulary.json"), "w", encoding="utf-8"), indent=1, ensure_ascii=False)
print("vocabulary.json written:", ", ".join(f"{k} {len(x) if hasattr(x, '__len__') else ''}" for k, x in v.items() if not k.startswith("_")))
