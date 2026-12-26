"""The roadmap split has to stay navigable (docs/ROADMAP.md).

The roadmap reached 4,500 lines across 47 sections and was split into four
files. The split has exactly one failure mode, and it is the reason this test
exists: **a session that reads only ROADMAP.md will rebuild something already
done, or re-derive a decision already made.** With a single file that happened
three times, so it is not hypothetical.

Two facts are load-bearing and live outside the main file:

- HISTORY.md answers "has this been built?", the audit that found four of §2's
  six "quick wins" already done is in there.
- The licence constraint (AGPL-3.0: AGPL or MIT code may come in, nothing goes
  out to MIT) is stated on ROADMAP.md's first screen. ANALYSIS.md, which held
  §30 to §34, was retired on 2026-11-12 (INBOX 1784); those numbers resolve to
  short pointers in HISTORY.md, so a code comment citing them still lands.

So this checks that every file announces the others, that the two facts above
are reachable, and, the one that actually matters, that no section was lost
in the split.
"""

from __future__ import annotations

import re
from pathlib import Path

from scripts import by_month

DOCS = Path(__file__).resolve().parents[1] / "docs"
ROADMAP = DOCS / "ROADMAP.md"
COMPANIONS = {
    name: DOCS / "roadmap" / f"{name}.md" for name in ("BACKLOG", "HISTORY")
}


def test_the_split_lost_nothing():
    """Every numbered section §1-§36 resolves in exactly one file. A reference
    in a code comment that lands nowhere is the split having eaten something."""
    seen: dict[str, str] = {}
    for label, path in [("ROADMAP", ROADMAP), *COMPANIONS.items()]:
        body = by_month.whole(by_month.HISTORY) if label == "HISTORY" else path.read_text(encoding="utf-8")
        # A section split into (short pointer, real content) is fine and is how
        # §6 works: it was finished, so it lives in HISTORY, but the number is
        # kept in the backlog so a §6 reference still lands somewhere sensible.
        # A pointer is short and links to the file that holds the real thing.
        for match in re.finditer(r"(?m)^## (\d+[a-z]?)\. .*?(?=\n## |\Z)", body, re.S):
            number, section = match.group(1), match.group(0)
            is_pointer = len(section.split("\n")) < 10 and ".md)" in section
            if is_pointer:
                continue
            assert number not in seen, (
                f"§{number} has real content in both {seen[number]} and {label}"
            )
            seen[number] = label
    missing = [str(n) for n in range(1, 37) if str(n) not in seen]
    assert not missing, f"these sections resolve nowhere: {missing}"


def test_every_file_points_at_the_others():
    """Entering from any one of the four has to lead to the rest, that is the
    whole defence against reading one and stopping."""
    roadmap = ROADMAP.read_text(encoding="utf-8")
    for name in COMPANIONS:
        assert f"roadmap/{name}.md" in roadmap, f"ROADMAP.md never links to {name}.md"
    for name, path in COMPANIONS.items():
        body = path.read_text(encoding="utf-8")
        assert "../ROADMAP.md" in body, f"{name}.md never links back to ROADMAP.md"
        for other in COMPANIONS:
            if other != name:
                assert f"{other}.md" in body, f"{name}.md never links to {other}.md"


def test_the_two_load_bearing_facts_are_flagged_from_the_entry_point():
    """Someone reading only the first screen of ROADMAP.md must still learn
    that finished work and the licence constraint live elsewhere."""
    roadmap = ROADMAP.read_text(encoding="utf-8")
    # Anchored on the heading, not on a sentence inside it. This used to slice
    # at the literal "Ordered by *how much it unlocks*", which is prose: so
    # restructuring the list (exactly the thing this file is meant to survive)
    # made the assert raise `substring not found` rather than fail with a
    # reason. The "Next up" queue it then anchored on was retired to HISTORY on
    # 2026-11-30, so the boundary is now the first section heading: the opening
    # paragraphs, which is what a first-screen reader sees.
    marker = "\n## "
    assert marker in roadmap, "ROADMAP.md has no section headings"
    opening = roadmap[: roadmap.index(marker)]
    assert "AGPL" in opening and "MIT" in opening
    assert "HISTORY.md" in opening


def test_the_standing_caveat_survived_the_split():
    """It is the one warning that applies to every file, and the easiest thing
    to lose when a document is cut up."""
    opening = ROADMAP.read_text(encoding="utf-8")[:6000]
    assert "fake transport" in opening


def test_the_entry_point_stayed_readable():
    """The split exists because 4,500 lines is not readable in one sitting.
    A ROADMAP.md that grows back past this has quietly undone it."""
    assert len(ROADMAP.read_text(encoding="utf-8").split("\n")) < 2000
