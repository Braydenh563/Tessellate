"""judged2ledger.py <judged.md> [--dry]: one LEDGER row per `open` or
`needs-owner-or-device` row of a BACKLOG judge table.
Columns: id | verdict | area | plan | impact | effort | title | evidence"""
import re, sys, argparse, collections
sys.path.insert(0, "scripts")
import ledger
path = sys.argv[1]; dry = "--dry" in sys.argv
PLANS = {"graph", "chat", "whiteboard", "documents", "mindmap", "ui-modernisation", "timeline", "world-class", "general"}
seen = collections.Counter(); made = 0
clean = lambda s: re.sub(r"\s+", " ", s).strip()
for ln in open(path, encoding="utf-8"):
    cells = [c.strip() for c in ln.strip().strip("|").split("|")]
    if len(cells) < 8 or cells[0] in ("id", "") or set(cells[0]) <= set("-: "): continue
    bid, verdict, area, plan, impact, effort, title = cells[:7]
    evidence = " / ".join(cells[7:])
    verdict = verdict.lower().strip("`")
    seen[verdict] += 1
    if verdict not in ("open", "needs-owner-or-device"): continue
    plan = plan if plan in PLANS else "general"
    hw = verdict == "needs-owner-or-device"
    a = argparse.Namespace(plan=plan, status=("owner-call" if re.search(r"owner (decides|call|input|parked|looks)|owner's eyes|for the owner", (title + " " + evidence), re.I) else "blocked-hardware") if hw else "open",
        size=effort.upper()[:1] if effort.upper()[:1] in ("S", "M", "L") else "M",
        src=f"BACKLOG audit 2026-12-19, {bid}, area {area}, impact {impact}",
        evidence=clean(evidence), title=clean(title)[:400])
    made += 1
    print(bid, "(dry)" if dry else ledger.add(a))
print("verdicts", dict(seen), "rows made", made)
