"""Three-way merge of docs/roadmap/LEDGER.md by row id, during a conflicted merge.

Usage: python scratchpad/hub/ledger_merge.py  (then python scripts/ledger.py counts)
Starts from ours; a row theirs changed or removed against the base follows theirs;
a row only theirs added goes after the row that precedes it in theirs.
"""

import re
import subprocess

PATH = "docs/roadmap/LEDGER.md"
ROW = re.compile(r"^- \[[ x~]\] \*\*(L-[a-z-]+-\d+)\*\*")


def stage(n: int) -> list[str]:
    return subprocess.run(["git", "show", f":{n}:{PATH}"], capture_output=True, text=True, check=True).stdout.splitlines(keepends=True)


def rows(lines: list[str]) -> dict[str, str]:
    return {m.group(1): ln for ln in lines if (m := ROW.match(ln))}


base, ours, theirs = stage(1), stage(2), stage(3)
b, o, t = rows(base), rows(ours), rows(theirs)
out = []
for ln in ours:
    m = ROW.match(ln)
    if not m:
        out.append(ln)
        continue
    rid = m.group(1)
    if rid in b and b[rid] != t.get(rid):
        if rid in t:
            out.append(t[rid])
        continue
    out.append(ln)
present = {m.group(1) for ln in out if (m := ROW.match(ln))}
prev = None
for ln in theirs:
    m = ROW.match(ln)
    if not m:
        continue
    rid = m.group(1)
    if rid not in present and rid not in b:
        idx = next((i for i, x in enumerate(out) if prev and ROW.match(x) and ROW.match(x).group(1) == prev), None)
        if idx is None:
            out.append(ln)
        else:
            out.insert(idx + 1, ln)
        present.add(rid)
    prev = rid
with open(PATH, "w", encoding="utf-8") as fh:
    fh.writelines(out)
print("rows:", len(present))
