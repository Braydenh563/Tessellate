"""Source text: each fix was measured in a throttled browser, which the unit suite cannot run; these pins keep the measured shape from coming undone.

Source pins for the lag rows L702 to L708 and L-general-34.

Each row was measured in a Playwright run at a 4x CPU throttle (CDP `Emulation.setCPUThrottlingRate`),
medians of at least five runs, before and after in the same session; the numbers are in the
CHANGELOG lines and the LEDGER rows. These pins hold the shape of each fix so a later edit
cannot put the forced read back.
"""

from __future__ import annotations

import re
from pathlib import Path

from tests._css_paths import css08_text
from tests._app_js import frontend_text

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "frontend" / "js"
CSS = ROOT / "frontend" / "css"


def _fn(text: str, head: str) -> str:
    """The body of the function whose head line starts with `head`, by brace depth."""
    start = text.index(head)
    open_at = text.index("{", start)
    depth = 0
    for i in range(open_at, len(text)):
        depth += {"{": 1, "}": -1}.get(text[i], 0)
        if depth == 0:
            return text[start : i + 1]
    raise AssertionError(f"{head} does not close")


# L702: the equation palette's groups below the fold are not laid out (the first draw is pinned in test_math_editor_mount_reads_702.py).
def test_l702_palette_groups_below_the_fold_skip_layout() -> None:
    css = (CSS / "math-editor-lazy.css").read_text(encoding="utf-8")
    rule = re.search(r"\.math-editor-grid \{([^{}]*)\}", css)
    assert rule and "content-visibility: auto" in rule.group(1)
    assert "contain-intrinsic-size" in rule.group(1)




def test_l705_timeline_scroll_to_today_lays_out_once():
    #: The scroll itself is `timelineLandOn`, which a day picked in the month uses too.
    assert "timelineLandOn(section);" in _fn(frontend_text("timeline.js"), "function timelineScrollToToday")
    body = _fn(frontend_text("timeline.js"), "function timelineLandOn")
    assert "window.innerHeight" in body
    before = body.split("feed.style.paddingBottom")[0].replace(body[body.index("const gap = ") :].split(";", 1)[0], "")
    assert not re.search(r"clientHeight|offsetHeight|getBoundingClientRect|scrollHeight", before)


def test_l705_notes_rail_measures_after_layout():
    text = frontend_text("notes-list.js") + (JS / "notes-wire.js").read_text()
    render = _fn(text, "async function renderNotesRail")
    assert 'renderNotesRail.ro?.observe($("entry-list"))' in render
    assert "getBoundingClientRect" not in render
    assert "ResizeObserver" in text


def test_l705_art_sketch_starts_without_a_layout_read():
    text = (JS / "dash-art.js").read_text()
    setup = _fn(text, "p.setup = () =>")
    assert "clientWidth" not in setup
    assert "artLastWidth" in setup
    assert "artLastWidth = next" in text


def test_l706_the_look_is_never_written_on_the_companion_itself():
    """A write on `#nm-buddy` restyled its 647 descendants (109 ms at 4x); on the readers it is 0.4 to 1.1 ms."""
    text = frontend_text("avatars.js")
    assert not re.search(r'buddy\.style\.setProperty\("--nmb-(ex|ey|hx)"', text)
    assert "nameMarkBuddyAim.set = (buddy, name, value) => {" in text
    #: The rule moved with the companion's CSS into the characters sheet; css08_text reads both.
    assert re.search(r'@property --nmb-ex \{ syntax: "<number>"; inherits: false;', css08_text())
