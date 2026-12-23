"""Source text: the placeholder is swapped by a width rule in the browser, which pytest cannot lay out; it was measured in the running app (numbers below).

L-graph-112 (deep audit graph 2026-12-19, G-16): on a phone the graph's
search box clipped its own placeholder to "Highlight no". Measured at 390 px
(`ph.js`): the box is 101 px wide and "Highlight notes" 97 px at 13.6 px, with
the field's own padding and search decoration inside that. Under 600 px the
placeholder is the one word that fits; the accessible name is unchanged. "Find" since Layout joined the phone's
one row (2026-12-22): "Highlight" (58 px) was cut to "Hig"."""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SEARCH = (ROOT / "frontend" / "js" / "graph-search.js").read_text(encoding="utf-8")
HTML = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")


def test_the_placeholder_is_one_word_under_600px_and_follows_the_width():
    start = SEARCH.index("function graphSearchPlaceholder(")
    body = SEARCH[start : SEARCH.index("\n  }\n", start)]
    assert 'graphSearchNarrow.matches ? "Find" : "Highlight notes"' in body
    assert 'window.matchMedia("(max-width: 600px)")' in SEARCH
    assert 'graphSearchNarrow.addEventListener("change", graphSearchPlaceholder);' in SEARCH
    assert re.search(r"^  graphSearchPlaceholder\(\);$", SEARCH, re.M), "set at load, not only on a change"


def test_the_name_read_aloud_stays_whole():
    tag = re.search(r'<input id="graph-search"[^>]*>', HTML, re.S).group(0)
    assert 'placeholder="Highlight notes"' in tag
    assert 'aria-label="Highlight matching notes in the graph"' in tag
