"""Keep docs/roadmap/LEDGER.md in shape: add a row, close a row, recount.

    python scripts/ledger.py add --plan graph --status open --size S \
        --src "INBOX 1790" --evidence "graph-canvas.js:120 draws every label" "Gate labels by zoom"
    python scripts/ledger.py done L12 "built in abc1234, tests/test_x.py"
    python scripts/ledger.py counts
    python scripts/ledger.py range BRANCH [START]     # hand BRANCH fifty numbers of its own (the hub, or the worker)
    python scripts/ledger.py merge BASE OURS THEIRS   # the git merge driver (.gitattributes, scripts/orient.sh)

New rows get `L-<plan>-<n>` ids. A worker's branch (`claude/w-...`, `agent/...`)
numbers its rows only inside the range it was given (scripts/ledger_ranges.txt):
two branches that each took the highest number plus one met on one id in 88 of the
617 merges of 2026-12-19 to 12-22 (L-general-3705). `done` moves the row to HISTORY.md, "Moved from the
LEDGER", with its evidence, and recounts; `tests/test_ledger.py` checks the
counts table against the rows.
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LEDGER = ROOT / "docs" / "roadmap" / "LEDGER.md"
HISTORY = ROOT / "docs" / "roadmap" / "HISTORY.md"
#: `branch start` a line, fifty numbers from `start`. Tracked, so every branch cut later sees what is given; no two
#: ranges may overlap (tests/test_ledger.py), which is what a merge of two hand-outs would show.
RANGES = ROOT / "scripts" / "ledger_ranges.txt"
RANGE = 50
WORKER = re.compile(r"^(?:claude/w-|agent/)")
PLANS = ("graph", "chat", "whiteboard", "documents", "mindmap", "ui-modernisation", "timeline", "world-class", "general")
STATUSES = ("open", "partly", "owner-call", "blocked-hardware")
ROW = re.compile(r"^- \[ \] \*\*(L[\w-]+)\*\* `([a-z-]+)` ([a-z-]+), ([SML]): ", re.M)
COUNT = re.compile(r"^\| ([a-z-]+) \| (\d+) \| \d+ \| \d+ \| \d+ \| \d+ \| \d+ \|$", re.M)
HISTORY_HEAD = "## Moved from the LEDGER"


def rows(text: str) -> list[tuple[str, str, str]]:
    return [(m.group(1), m.group(2), m.group(3)) for m in ROW.finditer(text)]


def table(text: str) -> dict[str, tuple[int, ...]]:
    """Per plan: plan-file open, LEDGER open, partly, owner calls, hardware, total."""
    plan_open = {m.group(1): int(m.group(2)) for m in COUNT.finditer(text)}
    out = {}
    for p in PLANS:
        mine = [s for _, plan, s in rows(text) if plan == p]
        o, pa = mine.count("open"), mine.count("partly")
        po = plan_open.get(p, 0)
        out[p] = (po, o, pa, mine.count("owner-call"), mine.count("blocked-hardware"), po + o + pa)
    out["all"] = tuple(sum(v[i] for v in out.values()) for i in range(6))
    return out


def recount(text: str) -> str:
    #: One row per plan: a union merge of two branches' tables once stacked 38 `| all |` rows.
    seen: set[str] = set()
    kept = []
    for line in text.split("\n"):
        m = COUNT.match(line)
        if m and m.group(1) in seen:
            continue
        if m:
            seen.add(m.group(1))
        kept.append(line)
    text = "\n".join(kept)
    for p, v in table(text).items():
        text = re.sub(rf"^\| {re.escape(p)} \|( \d+ \|){{6}}$", f"| {p} | " + " | ".join(map(str, v)) + " |", text, flags=re.M)
    return text


def history() -> str:
    """HISTORY.md and its older months: a closed id is taken whichever file holds its row."""
    # Here, not at the top: git runs the merge driver from whatever checkout it stands in, and a merge needs no history.
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import by_month

    return by_month.whole((HISTORY, HISTORY.parent / "history", "")) if HISTORY.exists() else ""


def taken_ids(plan: str, *texts: str) -> set[int]:
    """Every number used for this plan's rows, open (LEDGER) or closed (HISTORY): a closed id is never reissued."""
    pat = re.compile(rf"\*\*L-{re.escape(plan)}-(\d+)\*\*")
    return {int(m.group(1)) for text in texts for m in pat.finditer(text)}


def next_id(plan: str, ledger_text: str, history_text: str, start: int | None = None) -> str:
    """The next number: past every one used, or, from `start`, the first free one of a branch's own fifty."""
    taken = taken_ids(plan, ledger_text, history_text)
    if start is None:
        return f"L-{plan}-{max(taken, default=0) + 1}"
    free = next((n for n in range(start, start + RANGE) if n not in taken), None)
    if free is None:
        sys.exit(f"the range {start} to {start + RANGE - 1} is used up: python scripts/ledger.py range BRANCH")
    return f"L-{plan}-{free}"


def ranges(text: str) -> list[tuple[str, int]]:
    return [(b, int(n)) for b, n in (ln.split() for ln in text.splitlines() if ln.strip() and not ln.startswith("#"))]


def overlaps(given: list[tuple[str, int]]) -> list[tuple[str, str]]:
    """The neighbours whose fifty numbers meet."""
    in_order = sorted(given, key=lambda g: g[1])
    return [(a[0], b[0]) for a, b in zip(in_order, in_order[1:]) if b[1] < a[1] + RANGE]


def give_range(branch: str, start: int | None = None) -> int:
    """Write down fifty numbers for `branch`: from `start`, or past every number used or given so far."""
    given = ranges(RANGES.read_text(encoding="utf-8"))
    if start is None:
        texts = (LEDGER.read_text(encoding="utf-8"), history())
        used = max((max(taken_ids(p, *texts), default=0) for p in PLANS), default=0)
        start = (max([used, *(n + RANGE - 1 for _, n in given)]) // RANGE + 1) * RANGE
    clash = overlaps([*given, (branch, start)])
    if clash:
        sys.exit(f"{start} to {start + RANGE - 1} meets a range already given: {clash[0][0]}, {clash[0][1]}")
    with RANGES.open("a", encoding="utf-8") as f:
        f.write(f"{branch} {start}\n")
    return start


def _branch() -> str:
    return subprocess.run(["git", "branch", "--show-current"], cwd=ROOT, capture_output=True, text=True, check=False).stdout.strip()


def start_for(branch: str) -> int | None:
    """Where `branch` numbers from: its latest range; None (past the highest) for a branch only one session adds to."""
    mine = [n for b, n in ranges(RANGES.read_text(encoding="utf-8")) if b == branch]
    if not mine and WORKER.match(branch):
        sys.exit(f"{branch} has no range of row numbers: python scripts/ledger.py range {branch} [the start your brief names]")
    return mine[-1] if mine else None


def add(a: argparse.Namespace) -> str:
    text = LEDGER.read_text(encoding="utf-8")
    rid = next_id(a.plan, text, history(), start_for(_branch()))
    title = a.title.strip().rstrip(".")
    line = f"- [ ] **{rid}** `{a.plan}` {a.status}, {a.size}: {title}. From {a.src}." + (f" Evidence: {a.evidence}" if a.evidence else "")
    head = {"owner-call": "## Owner calls", "blocked-hardware": "## Needs hardware"}.get(a.status, f"## {a.plan}")
    i = text.index(head + "\n")
    j = text.find("\n## ", i + 1)
    j = len(text) if j < 0 else j
    block = text[i:j].rstrip("\n") + "\n" + line + "\n"
    LEDGER.write_text(recount(text[:i] + block + text[j:]), encoding="utf-8")
    return rid


def done(rid: str, evidence: str) -> None:
    text = LEDGER.read_text(encoding="utf-8")
    m = re.search(rf"^- \[ \] \*\*{re.escape(rid)}\*\* .*\n", text, re.M)
    if not m:
        sys.exit(f"{rid} is not an open LEDGER row")
    LEDGER.write_text(recount(text[: m.start()] + text[m.end():]), encoding="utf-8")
    hist = HISTORY.read_text(encoding="utf-8")
    if HISTORY_HEAD not in hist:
        hist = hist.rstrip("\n") + f"\n\n{HISTORY_HEAD}\n"
    i = hist.index(HISTORY_HEAD) + len(HISTORY_HEAD) + 1
    moved = m.group(0).replace("- [ ]", "- [x]", 1).rstrip("\n") + f" Built: {evidence}\n"
    HISTORY.write_text(hist[:i] + moved + hist[i:], encoding="utf-8")


def _split(text: str) -> tuple[list[str], dict[str, str], dict[str, str]]:
    """The text without its rows (counts zeroed), the rows by id, and the heading each row is under."""
    frame, found, under, head = [], {}, {}, ""
    for line in text.split("\n"):
        m = ROW.match(line)
        if m:
            if m.group(1) in found:
                raise ValueError(f"{m.group(1)} is there twice")
            found[m.group(1)], under[m.group(1)] = line, head
            continue
        head = line if line.startswith("## ") else head
        c = COUNT.match(line)
        frame.append(f"| {c.group(1)} |" if c else line)
    return frame, found, under


def merged(base: str, ours: str, theirs: str) -> str:
    """The three-way merge by row id. Raises ValueError where a person has to choose: the same row changed in two ways,
    one new id used for two rows, or the text around the rows changed on both sides."""
    (bf, b, b_under), (of, o, _), (tf, t, t_under) = _split(base), _split(ours), _split(theirs)
    if tf not in (bf, of):
        if of != bf:
            raise ValueError("the text around the rows changed on both sides")
        return merged(base, theirs, ours)
    clash = [r for r in {*o, *t} if len({b.get(r), o.get(r), t.get(r)}) == 3 or (r not in b and r in o and r in t and o[r] != t[r])]
    if clash:
        raise ValueError(f"changed on both sides: {', '.join(sorted(clash))}")
    # A row theirs changed, moved or closed leaves; what is left of it goes back in where theirs has it.
    moved = {r for r in b if r in o and (t.get(r) != b[r] or t_under[r] != b_under[r])}
    out = [ln for ln in ours.split("\n") if not (m := ROW.match(ln)) or m.group(1) not in moved]
    here = {r for r in o if r not in moved}
    before = under = ""
    for line in theirs.split("\n"):
        m = ROW.match(line)
        if m and m.group(1) not in here and (m.group(1) not in b or m.group(1) in moved):
            # The row it stood after may be closed here: then it goes first under its heading.
            at = next((i for mark in (before, under) if mark for i, ln in enumerate(out) if ln.startswith(mark)), None)
            if at is None:
                raise ValueError(f"no place for {m.group(1)}")
            out.insert(at + 1, line)
            here.add(m.group(1))
        if m and m.group(1) in here:
            before = line[: m.end()]
        elif line.startswith("## "):
            before = under = line
    return recount("\n".join(out))


def merge(base: str, ours: str, theirs: str) -> int:
    """git's merge driver: the result goes into `ours`; 1 leaves the usual conflict markers for a person."""
    try:
        text = merged(*(Path(f).read_text(encoding="utf-8") for f in (base, ours, theirs)))
    except ValueError as why:
        print(f"LEDGER.md: {why}", file=sys.stderr)
        return 1 if subprocess.run(["git", "merge-file", "-L", "ours", "-L", "base", "-L", "theirs", ours, base, theirs], check=False).returncode else 0
    Path(ours).write_text(text, encoding="utf-8")
    return 0


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("add")
    a.add_argument("--plan", choices=PLANS, required=True)
    a.add_argument("--status", choices=STATUSES, default="open")
    a.add_argument("--size", choices=("S", "M", "L"), default="M")
    a.add_argument("--src", required=True)
    a.add_argument("--evidence", default="")
    a.add_argument("title")
    d = sub.add_parser("done")
    d.add_argument("id")
    d.add_argument("evidence")
    sub.add_parser("counts")
    r = sub.add_parser("range")
    r.add_argument("branch")
    r.add_argument("start", type=int, nargs="?")
    g = sub.add_parser("merge")
    for side in ("base", "ours", "theirs"):
        g.add_argument(side)
    args = ap.parse_args()
    if args.cmd == "add":
        print(add(args))
    elif args.cmd == "done":
        done(args.id, args.evidence)
    elif args.cmd == "range":
        print(give_range(args.branch, args.start))
    elif args.cmd == "merge":
        sys.exit(merge(args.base, args.ours, args.theirs))
    else:
        LEDGER.write_text(recount(LEDGER.read_text(encoding="utf-8")), encoding="utf-8")
        for p, v in table(LEDGER.read_text(encoding="utf-8")).items():
            print(p, *v)


if __name__ == "__main__":
    main()
