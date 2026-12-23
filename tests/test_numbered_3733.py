"""Source text: a second copy of the helper is a fact about the code, seen by no answer.

One home for a figure with its noun (L-general-3733): eight private copies of it had drifted, so "2 categorys" came back."""

import re
from pathlib import Path

from tessellate.core.listing import numbered

SRC = Path(__file__).resolve().parents[1] / "src" / "tessellate"


def test_the_noun_agrees_with_the_figure():
    assert [numbered(n, "note") for n in (0, 1, 2)] == ["0 notes", "1 note", "2 notes"]
    assert numbered(3, "category") == "3 categories" and numbered(2, "day") == "2 days"


def test_no_module_writes_its_own():
    own = re.compile(r"def _\w+\(n: int, \w+: str\) -> str:\n(?:    (?:#|\"\"\").*\n)*    return f\"\{n\} \{\w+\}")
    found = [str(p.relative_to(SRC)) for p in SRC.rglob("*.py") if own.search(p.read_text(encoding="utf-8"))]
    assert not found, f"core/listing.numbered says it: {found}"
