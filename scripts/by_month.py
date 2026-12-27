"""Cut CHANGELOG.md and docs/roadmap/HISTORY.md by month: the newest month stays, each older one has a file of its own.

    python scripts/by_month.py          # cut both; run it when a month has ended (it is a no-op within one)

CHANGELOG.md had grown to 3.4 MB and HISTORY.md to 8.7 MB, read whole by every tool that opens them and by git at every
merge (L-general-3710). `docs/changelog/2026-11.md` holds November's releases and `docs/roadmap/history/2026-11.md` what
was built in November; the app's What's new pages on from CHANGELOG.md into the months (`/changelog` in api/app.py).
Nothing is reworded but where a relative link starts from: `whole()` is every line, newest month first. An entry goes by the newest date it carries, and one
with no date goes with the entry before it.
"""

from __future__ import annotations

import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CHANGELOG = (ROOT / "CHANGELOG.md", ROOT / "docs" / "changelog", "Changelog")
HISTORY = (ROOT / "docs" / "roadmap" / "HISTORY.md", ROOT / "docs" / "roadmap" / "history", "What was built")
MONTH = re.compile(r"\b(20\d\d-(?:0[1-9]|1[0-2]))-\d\d\b")
#: Before this the project did not exist: an older date in an entry is one it quotes.
FIRST = "2026-07"
SECTION = re.compile(r"^(?=## )", re.M)
ROW = re.compile(r"^(?=- \[x\] \*\*)", re.M)
ROWS_HEAD = "## Moved from the LEDGER"
LINK = re.compile(r"(?<=\]\()(?![a-z][a-z0-9+.-]*:|[/#])[^)\s]+(?=\))", re.I)


def older_files(kind: tuple[Path, Path, str]) -> list[Path]:
    return sorted(kind[1].glob("20??-??.md"), reverse=True)


def body(text: str) -> str:
    """A month file without its own title."""
    return text[SECTION.search(text).start():] if SECTION.search(text) else ""


def _way(kind: tuple[Path, Path, str]) -> str:
    """From a month's file back to where the first file is: `../`, or `../../`."""
    return Path(os.path.relpath(kind[0].parent, kind[1])).as_posix() + "/"


def moved_links(kind: tuple[Path, Path, str], text: str) -> str:
    """Text for a month's file: a link that pointed at a file from the first one still does, a folder or two down."""
    def out(link: re.Match) -> str:
        return _way(kind) + link[0] if _there(kind, link[0]) else link[0]
    return LINK.sub(out, text)


def _there(kind: tuple[Path, Path, str], link: str) -> bool:
    return (kind[0].parent / link.split("#")[0]).is_file()


def _as_written(kind: tuple[Path, Path, str], text: str) -> str:
    def back(link: re.Match) -> str:
        first = link[0].removeprefix(_way(kind))
        return first if first != link[0] and _there(kind, first) else link[0]
    return LINK.sub(back, text)


def whole(kind: tuple[Path, Path, str]) -> str:
    """Every line of the record: the newest month's file, then the older ones."""
    return "".join([kind[0].read_text(encoding="utf-8"), *(_as_written(kind, body(f.read_text(encoding="utf-8"))) for f in older_files(kind))])


def newest(text: str) -> str:
    """The month the record is in: the latest one a section heading names."""
    return max((m for h in re.findall(r"^## .*", text, re.M) for m in MONTH.findall(h)), default="")


def _month(entry: str, latest: str, before: str) -> str:
    head = entry.split("\n", 1)[0]
    for where in (head, entry):
        found = [m for m in MONTH.findall(where) if FIRST <= m <= latest]
        if found:
            return max(found)
    return before


def split(text: str) -> tuple[str, dict[str, str]]:
    """What stays, and each older month's text. Sections move whole; the closed LEDGER rows move one by one, under the
    same heading in their month's file."""
    latest = newest(text)
    first, *sections = SECTION.split(text) if text.startswith("## ") is False else ["", *SECTION.split(text)[1:]]
    kept, months, at = [first], {}, latest
    for section in sections:
        head = section.split("\n", 1)[0]
        if head.startswith(ROWS_HEAD):
            top, *rows = ROW.split(section)
            here = [top]
            per: dict[str, list[str]] = {}
            for row in rows:
                at = _month(row, latest, at)
                (here if at == latest else per.setdefault(at, [])).append(row)
            if len(here) > 1 or not rows:
                kept.append("".join(here))
            for month, moved in per.items():
                months.setdefault(month, []).append(f"{head}\n\n{''.join(moved)}".rstrip("\n") + "\n\n")
            continue
        at = latest if "[Unreleased]" in head else _month(section, latest, at)
        (kept if at == latest else months.setdefault(at, [])).append(section)
    return "".join(kept), {m: "".join(parts) for m, parts in months.items()}


def cut(kind: tuple[Path, Path, str]) -> list[Path]:
    """Move every older month out of the first file, above what its month's file already holds. A section or row a merge
    brought back is dropped when the month's file has it word for word."""
    path, folder, title = kind
    kept, months = split(path.read_text(encoding="utf-8"))
    written = []
    for month, text in sorted(months.items()):
        text = moved_links(kind, text)
        out = folder / f"{month}.md"
        old = body(out.read_text(encoding="utf-8")) if out.exists() else ""
        have = {s.strip() for s in SECTION.split(old)}
        new = "".join(s for s in SECTION.split(text) if s.strip() and s.strip() not in have)
        folder.mkdir(parents=True, exist_ok=True)
        out.write_text(f"# {title}, {month}\n\n{new}{old}", encoding="utf-8")
        written.append(out)
    if months:
        path.write_text(kept, encoding="utf-8")
    return written


def once(path: Path) -> int:
    """Drop each long line said again further down: the union merge keeps both branches' copy. The first one stays."""
    seen: set[str] = set()
    kept = []
    lines = path.read_text(encoding="utf-8").split("\n")
    for line in lines:
        long = line.startswith("- ") and len(line) > 80
        if long and line in seen:
            continue
        if long:
            seen.add(line)
        kept.append(line)
    if len(kept) != len(lines):
        path.write_text("\n".join(kept), encoding="utf-8")
    return len(lines) - len(kept)


def main() -> int:
    print(f"CHANGELOG.md: {once(CHANGELOG[0])} lines a merge had doubled dropped")
    for kind in (CHANGELOG, HISTORY):
        moved = cut(kind)
        print(f"{kind[0].name}: {kind[0].stat().st_size:,} bytes, moved {', '.join(f.stem for f in moved) or 'nothing'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
