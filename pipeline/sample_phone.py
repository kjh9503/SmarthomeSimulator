"""Draw the phone model of one profile (agreed 2026-12-30: the battery differs from phone to phone).

  python3 pipeline/sample_phone.py profiles/ID.json [--seed N] [--model "Galaxy S24"]

Not the LLM's choice and not the persona's: every model of PHONES (smarthome_sim/phone.py) is as likely as the others [assume: no figures for who
owns which were looked for]. --model sets it by hand. How old the battery is is left out: no figures found."""
import argparse
import json
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from smarthome_sim.phone import PHONES


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("profile")
    ap.add_argument("--seed", type=int)
    ap.add_argument("--model", choices=list(PHONES))
    o = ap.parse_args()
    prof = json.load(open(o.profile, encoding="utf-8"))
    seed = o.seed if o.seed is not None else prof["simulation"]["seed"]
    prof["phone"] = dict(model=o.model or random.Random(seed * 47 + 501).choice(list(PHONES)), source="set by hand" if o.model else f"drawn, seed {seed}")
    with open(o.profile, "w", encoding="utf-8") as f:
        f.write(json.dumps(prof, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps(prof["phone"]))


if __name__ == "__main__":
    main()
