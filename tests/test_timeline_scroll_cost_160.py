"""Source text: the cost is a frame trace at 4x CPU in a browser, so the causes it found are pinned in the source.

L-general-160: what a Timeline wheel scroll costs in style and paint.

Traced at 4x CPU over 15 wheel ticks on a 2,000-note feed (CHANGELOG has the numbers):
`rowWindowQueue`'s frame pump read every queued shell's box inside its animation frame,
right after the last frame's fills, so each frame paid a forced style and layout pass; and
each row that slid under a resting pointer eased its hover ground over ten frames, a style
recalc and a page repaint per frame. The pump now ranks shells by the distance the observer
measured, and the feed stands its hover fade down while it scrolls.
"""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ROW_WINDOW = (ROOT / "frontend/js/row-window.js").read_text(encoding="utf-8")
SCRUBBER_JS = (ROOT / "frontend/js/timeline-scrubber.js").read_text(encoding="utf-8")


def _body(source: str, name: str) -> str:
    start = source.index(f"function {name}(")
    return source[start : source.index("\n  }\n", start)]


def test_the_row_pump_reads_no_layout_in_its_frame():
    pump = _body(ROW_WINDOW, "pump")
    assert "getBoundingClientRect" not in pump and "offset" not in pump
    near = _body(ROW_WINDOW, "near")
    assert "boundingClientRect" in near and "rootBounds" in near
    assert "queue.near(target, entry)" in ROW_WINDOW


def test_the_breathing_marks_hold_while_the_feed_scrolls():
    # Composited or not, a running animation is restyled on every main frame: 94 recalcs in 15 ticks at 4x.
    css = (ROOT / "frontend/css/03-dashboard-widgets.css").read_text(encoding="utf-8")
    pause = css[css.index(".emblem-art:is(.is-paused, .is-held)") :]
    assert "animation-play-state: paused" in pause[: pause.index("}")]


def test_the_feed_flags_its_own_scroll_and_the_rule_names_built_rows_only():
    wire = SCRUBBER_JS[SCRUBBER_JS.index('$("timeline-scroll").addEventListener("scroll"') :][:400]
    assert "hold(true)" in wire and "hold(false)" in wire and "passive: true" in wire
    hold = SCRUBBER_JS[SCRUBBER_JS.index("const hold = (on)") :].split("\n")[0]
    assert 'toggleAttribute("data-feed-scrolling", on)' in hold and 'classList.toggle("is-held", on)' in hold
    # Blink keys invalidation by attribute name: under `data-scrolling` (whose page rules name `li`) the flag
    # restyled all 300 row shells on each set and clear, 115 ms over 15 ticks at 4x.
    css = "".join(p.read_text(encoding="utf-8") for p in sorted((ROOT / "frontend/css").glob("*.css")))
    rules = re.findall(r"(?:(?<=[{}])|\A)([^{}]*\[data-feed-scrolling\][^{}]*)\{([^}]*)\}", css)
    assert rules, "the feed's scroll rule is gone"
    for selector, body in rules:
        assert selector.strip().endswith(".timeline-row"), "a bare li here restyles every row shell"
        assert "transition: none" in body
