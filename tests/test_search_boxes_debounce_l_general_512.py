"""Source text: typing needs a browser to drive, so the one shared pause is read where each box wires it.

L-general-512, Playwright `page.on('request')` typing 25 characters at 200 ms a key: documents 25 GET /documents,
reminders 25 GET /read, timeline 25 GET /read, graph 25 GET /read/filter (the Library search was 25 as well under its
150 ms pause). After: 1 each. The dashboard widget filter sends none (0 before and after; it filters in the page)."""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def js(name: str) -> str:
    return (ROOT / "frontend/js" / name).read_text(encoding="utf-8")


def test_one_helper_with_one_pause_lives_in_prefs():
    text = js("prefs.js")
    assert "function debounced(fn, ms = SEARCH_PAUSE_MS)" in text
    pause = int(re.search(r"const SEARCH_PAUSE_MS = (\d+);", text).group(1))
    assert 250 <= pause <= 500, "longer than a typist's gap (200 ms a key measured), short enough to feel live"


def test_every_search_box_waits_on_the_shared_pause():
    assert 'addEventListener("input", debounced(' in js("library-selectbars.js")  # documents
    assert 'addEventListener("input", debounced(runLibrarySearch))' in js("library-cards.js")
    box = js("timeline-scrubber.js")  # one binding: paint, then read the rest of the range
    assert '$("timeline-search").addEventListener("input", debounced(async () => {' in box and "paintTimeline();" in box
    assert "}, SEARCH_PAUSE_MS);" in js("graph-search.js")  # its timer stays, the pause is the shared one
    quick = js("quickadd.js")  # reminders and the timeline's chips
    assert "debounced(() => qaStart(state))" in quick and "QA_WAIT_MS" not in quick


def test_no_box_keeps_a_private_timer_for_its_typing():
    assert "librarySearchDebounceTimeout" not in js("library-cards.js")
    assert "timelineSearchDebounceTimeout" not in js("timeline-scrubber.js")
    assert "}, 150);" not in js("graph-search.js")
