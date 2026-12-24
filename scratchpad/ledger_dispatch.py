"""Regenerate LEDGER.md's Dispatch table from the open and partly rows.

Area: the row's `area X` (BACKLOG audit), else its deep-audit surface, else its plan.
Impact: BACKLOG `impact N`; deep-audit [high]/[med-high] 3, [med]/[medium] 2, [low] 1;
an owner report 3; anything else (reviewer follow-ups, agents) 2.
Rows sort by impact, then size (S, M, L), then LEDGER order.
Usage: python scratchpad/ledger_dispatch.py [--write]
"""

from __future__ import annotations

import datetime as dt
import re
import sys
from collections import defaultdict
from pathlib import Path

LEDGER = Path(__file__).resolve().parents[1] / "docs/roadmap/LEDGER.md"
ROW = re.compile(r"^- \[ \] \*\*(L-[a-z-]+-\d+)\*\* `([a-z-]+)` (open|partly), ([SML]): (.*)$")
SURFACE = {
    "ai": "chat-ai", "composer": "composer", "ux": "design-system", "notes": "notes",
    "code": "code-editor", "graph": "graph", "shell": "shell-settings", "extras": "extras",
    "board": "whiteboard", "harness": "harness", "perf": "performance", "docs": "documents",
    "backend": "backend",
}
PLAN = {"chat": "chat-ai", "ui-modernisation": "design-system"}
SEVERITY = {"high": 3, "med-high": 3, "medium-high": 3, "med": 2, "medium": 2, "low": 1}


def classify(plan: str, text: str) -> tuple[str, int]:
    m = re.search(r"area ([a-z-]+), impact (\d)", text)
    if m:
        return m.group(1), int(m.group(2))
    m = re.search(r"From deep audit ([a-z]+) ", text)
    area = SURFACE.get(m.group(1), m.group(1)) if m else PLAN.get(plan, plan)
    sev = re.match(r"\[([a-z-]+)\]", text)
    if sev and sev.group(1) in SEVERITY:
        return area, SEVERITY[sev.group(1)]
    return area, 3 if re.search(r"From (owner|INBOX)", text) else 2


def table(lines: list[str]) -> list[str]:
    areas: dict[str, list[tuple[int, int, int, str, str]]] = defaultdict(list)
    for i, line in enumerate(lines):
        m = ROW.match(line)
        if m:
            rid, plan, _status, size, text = m.groups()
            area, impact = classify(plan, text)
            areas[area].append((-impact, "SML".index(size), i, rid, size))
    order = sorted(areas, key=lambda a: (-sum(r[0] == -3 for r in areas[a]), -len(areas[a]), a))
    out = ["| Area | Rows | Impact 3, 2, 1 | Sizes S, M, L | First rows |", "| --- | --- | --- | --- | --- |"]
    for a in order:
        rows = sorted(areas[a])
        imp = ", ".join(str(sum(r[0] == -k for r in rows)) for k in (3, 2, 1))
        siz = ", ".join(str(sum(r[4] == s for r in rows)) for s in "SML")
        first = ", ".join(r[3] for r in rows[:3])
        out.append(f"| {a} | {len(rows)} rows | {imp} | {siz} | {first} |")
    return out


def main() -> None:
    lines = LEDGER.read_text(encoding="utf-8").split("\n")
    start = lines.index("## Dispatch")
    head = next(i for i in range(start, len(lines)) if lines[i].startswith("| Area |"))
    end = next(i for i in range(head, len(lines)) if not lines[i].startswith("|"))
    new = table(lines)
    today = dt.date.today().isoformat()
    lines[start + 2] = re.sub(r"\(counted [0-9-]+\)", f"(counted {today})", lines[start + 2])
    lines[head:end] = new
    if "--write" in sys.argv:
        LEDGER.write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(new))


if __name__ == "__main__":
    main()
