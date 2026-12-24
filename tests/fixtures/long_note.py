"""One long note of ordinary prose for the speed checks: every seeded note is a few hundred characters, so a save
that grew faster than its text was never seen (audit 1222 a3). The words are the repo's own manual's, so they hold the
topics, names and near-synonyms a real note does; a repeated sentence does not (176 ms at 3 KB against 9.9 s at 10 KB)."""

from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path

DOCS = Path(__file__).resolve().parents[2] / "docs"


@lru_cache(maxsize=1)
def _prose() -> str:
    text = "\n\n".join((DOCS / name).read_text(encoding="utf-8") for name in ("WORKING.md", "ARCHITECTURE.md", "DESIGN.md"))
    text = re.sub(r"[`*#|\[\]()<>_/]", " ", re.sub(r"https?:\S+", "", text))
    paragraphs = [re.sub(r"\s+", " ", part).strip() for part in text.split("\n\n")]
    return "\n\n".join(part for part in paragraphs if len(part) > 120)


def prose(chars: int) -> str:
    """The first `chars` characters of it, under a title."""
    body = _prose()
    assert len(body) >= chars, "the manual is shorter than the note asked for"
    return "# Notes on the works\n\n" + body[:chars]
