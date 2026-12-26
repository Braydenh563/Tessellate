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
    assert "hold(true)" in wire and "passive: true" in wire
    # The marks move again when the wheel rests; the flag (and so the rows' hover) clears on the pointer's next
    # move: the row left under a resting pointer faded its ground in, 12 of 21 repaints (15 ticks of 120px, 4x).
    assert "marks(false)" in wire and '"pointermove", moved, { once: true' in wire
    assert "const moved = () => { if (!still) hold(false); };" in SCRUBBER_JS
    hold = SCRUBBER_JS[SCRUBBER_JS.index("const hold = (on)") :].split("\n")[0]
    assert 'toggleAttribute("data-feed-scrolling", on)' in hold and "marks(on)" in hold
    marks = SCRUBBER_JS[SCRUBBER_JS.index("const marks = (on)") :].split("\n")[0]
    assert 'classList.toggle("is-held", on)' in marks
    # Blink keys invalidation by attribute name: under `data-scrolling` (whose page rules name `li`) the flag
    # restyled all 300 row shells on each set and clear, 115 ms over 15 ticks at 4x.
    css = "".join(p.read_text(encoding="utf-8") for p in sorted((ROOT / "frontend/css").glob("*.css")))
    rules = re.findall(r"(?:(?<=[{}])|\A)([^{}]*\[data-feed-scrolling\][^{}]*)\{([^}]*)\}", css)
    assert rules, "the feed's scroll rule is gone"
    for selector, body in rules:
        selector = selector.strip().split("*/")[-1].strip()
        if ":not([data-feed-scrolling])" in selector:  # the hover ground, held off while it scrolls
            assert selector.endswith(".timeline-row:hover"), "a bare li here restyles every row shell"
            continue
        assert selector.endswith(".timeline-row"), "a bare li here restyles every row shell"
        assert "transition: none" in body


def test_the_hover_ground_waits_while_the_feed_scrolls():
    css = (ROOT / "frontend/css/06-timeline-dialogs.css").read_text(encoding="utf-8")
    assert ".timeline-scroll:not([data-feed-scrolling]) .timeline-feed .timeline-row:hover {" in css
    assert "\n.timeline-feed .timeline-row:hover {" not in css


def test_the_queue_measures_its_gap_from_the_window_not_the_margin():
    # `rootBounds` is the root grown by the margin: measured from it every queued shell read 0 (always due).
    near = _body(ROW_WINDOW, "near")
    assert "rootBounds.top + ROW_WINDOW_MARGIN_PX" in near and "rootBounds.bottom - ROW_WINDOW_MARGIN_PX" in near


def test_the_timeline_builds_its_rows_a_batch_at_a_time():
    # Two rows a frame was a DOM change and a page repaint in every frame of a scroll (81 in 15 ticks of 400px).
    queue = ROW_WINDOW[ROW_WINDOW.index("function rowWindowQueue(") :]
    queue = queue[: queue.index("\n  }\n")]
    assert "batch = 0" in queue and "shells.size >= batch" in queue and "ROW_WINDOW_REST_MS" in queue
    assert "order.slice(0, batch || ROW_WINDOW_PER_FRAME)" in queue
    assert "rowWindowQueue(runs, fill, () => off, o.batch)" in ROW_WINDOW
    timeline = (ROOT / "frontend/js/timeline.js").read_text(encoding="utf-8")
    assert "batch: TIMELINE_ROW_BATCH," in timeline
    # A batch is built before any of it is on screen: it fits inside the 1,200px margin at the 42px row measured.
    batch = int(re.search(r"const TIMELINE_ROW_BATCH = (\d+);", timeline).group(1))
    assert batch * 42 < int(re.search(r"const ROW_WINDOW_MARGIN_PX = (\d+);", ROW_WINDOW).group(1))


def test_the_strip_window_is_moved_by_the_compositor():
    # An SVG rect's y repainted the strip and the page on each move: 15 of a 15-tick scroll's frames.
    page = (ROOT / "frontend/index.html").read_text(encoding="utf-8")
    assert '<div id="timeline-scrubber-window" class="timeline-scrubber-window"></div>' in page
    css = (ROOT / "frontend/css/06-timeline-dialogs.css").read_text(encoding="utf-8")
    rule = css[css.index(".timeline-scrubber-window {") :]
    rule = rule[: rule.index("}")]
    assert "will-change: transform" in rule and "transform-origin: top" in rule
    draw = SCRUBBER_JS[SCRUBBER_JS.index("function drawTimelineWindow(") :]
    draw = draw[: draw.index("\n  }\n")]
    assert "style.transform = place" in draw and "setAttribute" not in draw


def test_the_grip_keeps_its_layer():
    css = (ROOT / "frontend/css/objmove-lazy.css").read_text(encoding="utf-8")
    rule = css[css.index("\n.obj-grip {") :]
    assert "will-change: opacity" in rule[: rule.index("}")]
