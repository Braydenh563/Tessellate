"""INBOX 1316: "the timeline side graph should scroll higher if I scroll to
future dates". The strip's span reaches the newest row and the week ahead,
and the empty days ahead are watched like rows, so the window rises with
the feed. The strip itself is drawn by the lazy labels file now."""

import re
import shutil
import subprocess
from pathlib import Path
from tests._app_js import frontend_text
from tests._js_scope import unwrapped

JS = Path(__file__).resolve().parent.parent / "frontend" / "js"


def _body(text: str, name: str) -> str:
    start = text.index(f"function {name}(")
    return text[start:text.index("\n}\n", start)]


def test_span_reaches_the_newest_row_and_the_week_ahead():
    span = _body(frontend_text("timeline.js"), "timelineDensitySpan")
    assert "timelineRows[0]" in span and "7 * 864e5" in span and "timelineSpanCache.head === head" in span


def test_empty_days_ahead_move_the_window():
    text = frontend_text("timeline.js")
    assert 'if (scale === "day") timelineWatchRow(section);' in _body(text, "timelineBucketSection")
    assert "el.dataset.empty ?" in _body(text, "drawTimelineWindow")


def test_the_strip_is_drawn_by_the_lazy_file():
    boot = frontend_text("timeline.js")
    assert "ok && drawTimelineStrip()" in _body(boot, "drawTimelineScrubber")
    assert "function drawTimelineStrip()" in unwrapped((JS / "timeline-ticks.js").read_text(encoding="utf-8"))


def test_the_strip_is_one_smooth_shape_with_every_day_in_it():
    """The owner, 2026-12-24: the strip was "looking worse", a ladder of blocks. One closed path, no slot left out."""
    text = unwrapped((JS / "timeline-ticks.js").read_text(encoding="utf-8"))
    at = text.index("const LEAN =")
    code = text[at : text.index("//: The density strip", at)]
    shares = "[0,0,0,1,0,0,0,0,0,0,0.2,0,0,0,0,0]"
    out = subprocess.run([shutil.which("node"), "-e", f"{code} console.log(timelineStripShape({shares}, 10))"], capture_output=True, text=True, check=True).stdout.strip()
    assert out.count("M") == 1 and out.endswith("Z") and "NaN" not in out
    handles = [float(x) for x in re.findall(r"Q (-?[\d.]+)", out)]
    assert handles[3] == 4.0 == min(handles), "the busiest slot reaches full depth"
    assert handles[14] == 39.0, "an empty stretch is the thin rail"
    assert handles[10] < 33, "a quiet day still shows"
