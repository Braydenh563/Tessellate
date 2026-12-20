"""The notes the money path reads, and the line an answer adds when the read stopped at its cap (L-chat-1103)."""

from __future__ import annotations

import re

#: The notes the money path reads: a page at a time, newest first, so a
#: notebook past one page is scanned whole, and at most this many hits are
#: read (the composer's cost, not the notebook's size, is the bound).
SCAN_PAGE = 400
SCAN_HITS = 400


class Scanned(list):
    """The notes a scan kept; `left_out` is true when more matched than `SCAN_HITS` and the older ones were dropped."""

    left_out: bool = False


def recorded_notes(list_page, holds=None) -> Scanned:  # noqa: ANN001
    """The newest notes `holds` is true of (by default, that record an amount or a measure). `list_page` is
    `manager.list_entries` bound to a session; scanning stops at `SCAN_HITS` hits, never at the first page
    (second eye F1: a notebook past 400 notes answered "no amounts"). `chat_pool` scans through it too."""
    from tessellate.ai.composer_money import records_amounts

    holds = holds or (lambda text: bool(re.search(r"\d", text)) and records_amounts(text))
    found: list = []
    offset = 0
    #: One hit past the cap is read so the answer can say older notes were left out (L-chat-1103).
    while len(found) <= SCAN_HITS:
        page = list_page(limit=SCAN_PAGE, offset=offset)
        found += [e for e in page if holds(e.content or "")]
        if len(page) < SCAN_PAGE:
            break
        offset += SCAN_PAGE
    kept = Scanned(found[:SCAN_HITS])
    kept.left_out = len(found) > SCAN_HITS
    return kept


def left_out_line(mode: str) -> str:
    """The sentence an answer over a capped scan ends with, so a total is never read as the whole notebook's."""
    if mode == "money":
        return f"Older spending was left out: I read the newest {SCAN_HITS} notes that record an amount."
    return f"Older notes were left out: I read the newest {SCAN_HITS} that matched."


