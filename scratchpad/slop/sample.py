"""Counts of audit.py / audit.js hits, or a seeded sample of one pattern with its code to read by hand.

    sample.py HITS.jsonl [MORE.jsonl]            # the table
    sample.py HITS.jsonl -p PATTERN [-n 20] [-c 6] [-w where]
"""
import argparse
import collections
import json
import random
from pathlib import Path

ap = argparse.ArgumentParser()
ap.add_argument("files", nargs="+")
ap.add_argument("-p")
ap.add_argument("-w")
ap.add_argument("-n", type=int, default=20)
ap.add_argument("-c", type=int, default=0)
a = ap.parse_args()
hits = [json.loads(line) for f in a.files for line in Path(f).read_text().splitlines()]
if not a.p:
    table = collections.defaultdict(lambda: [0, 0])
    for h in hits:
        table[h["p"], h["w"]][0] += 1
        table[h["p"], h["w"]][1] += h["k"]
    for (p, w), (c, k) in sorted(table.items()):
        print(f"{p:28} {w:16} {c:7} {k:8}")
else:
    pool = [h for h in hits if h["p"] == a.p and (not a.w or h["w"] == a.w)]
    print(len(pool), sum(h["k"] for h in pool))
    for h in random.Random(6364).sample(pool, min(a.n, len(pool))):
        print(f"\n* {h['f']}:{h['n']} ({h['k']}) {h['t']}")
        if a.c:
            lines = Path(h["f"]).read_text(errors="replace").splitlines()
            print("\n".join("    " + x[:150] for x in lines[h["n"] - 1:h["n"] - 1 + a.c]))
