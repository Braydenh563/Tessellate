"""Source text: lane LG, the owner's Windows lag log (0.8.0, graph tab, 42 notes, model off).

The browser costs are measured with `long-animation-frame` and event timing at 4x CPU (CDP), so these tests pin the
order of reads that removes them.

- `input 408ms pointerdown on div.dialog-head.nm-viewer-head (run 79 after 310)`: the companion's enlarged view is a
  movable panel, and a press on its head read the panel's box, the head's height, the snap inset (a computed style of
  the preview element) and four free-area boxes (`panelSafe`: the bars, the rail, every sidebar and docked panel)
  before anything had moved. The release then saved and synced every panel (`panelSave`, `panelPushSync`) for a
  press that moved nothing: `onpointerup done` 72 to 156ms, 70 to 153 of it forced layout. The reads wait for the
  first move, and a press that moved nothing saves nothing.
- `bundle.js TimerHandler:setTimeout 104ms (forced layout 80ms)` on the graph: not graph code. The Atlas flat swap's
  idle look (`atlasTailCalm.flat.soon`) asked the figure's animations (a style flush of whatever the graph had just
  written) and drew the picture's reads inside an idle callback, 109ms with 68 forced at 4x; it now runs on a clean
  page (`nmb.afterClean`).
"""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _head_down() -> str:
    src = (ROOT / "frontend" / "js" / "panel-movable.js").read_text(encoding="utf-8")
    return src.split("  function panelHeadDown(e) {", 1)[1].split("\n  //: Resize with the left", 1)[0]


def test_a_press_on_a_head_reads_nothing_until_the_pointer_moves() -> None:
    body = _head_down()
    press = body.split("const ready = () => {", 1)[0] + body.split("const move = (ev) => {", 1)[0].split("\n    };\n", 1)[1]
    for read in ("getBoundingClientRect", "offsetHeight", "panelInset(", "panelSafe("):
        assert read not in press, f"a press on a panel head reads {read} before the first move"
    first_move = body.split("const move = (ev) => {", 1)[1].split("\n    };", 1)[0]
    ready = body.split("const ready = () => {", 1)[1].split("\n    };", 1)[0]
    assert "getBoundingClientRect" in ready and "panelSafe(" in ready
    assert first_move.index("ready()") < first_move.index("panelClampMove("), "the first move reads before it places"


def test_a_press_that_moved_nothing_saves_and_syncs_nothing() -> None:
    body = _head_down()
    done = body.split("const done = (ev) => {", 1)[1].split("\n    };", 1)[0]
    assert "if (moved || zone) panelSave(panel);" in done, "a press that moved nothing saves and syncs every panel"


def test_the_flat_swap_looks_on_a_clean_page() -> None:
    src = (ROOT / "frontend" / "js" / "atlas-flat.js").read_text(encoding="utf-8")
    soon = src.split("atlasTailCalm.flat.soon = (buddy) => {", 1)[1].split("\n  };", 1)[0]
    assert "nmb.afterClean(look" in soon
    assert soon.index("nmb.afterClean(look") > soon.index("f.soonAt = idle(")


def test_a_press_far_from_the_companion_reads_no_box() -> None:
    src = (ROOT / "frontend" / "js" / "avatars-sync.js").read_text(encoding="utf-8")
    grab = src.split("// pull-grab:begin", 1)[1].split("// pull-grab:end", 1)[0]
    assert "far(event.clientX, event.clientY) || !drawn(" in grab, "the press asks every part's box before asking where it stands"


def test_moving_class_does_not_set_user_select_on_the_whole_panel():
    css = (ROOT / "frontend/css/panel-movable-lazy.css").read_text()
    i = css.index(".panel-moving,")
    block = css[i : css.index("}", i)]
    assert "user-select" not in block, "user-select inherits: the press restyles the whole panel"
