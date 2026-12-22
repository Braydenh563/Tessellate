"""Source text: the focus move and the Escape step run on a live canvas tab and its DOM, which no node test builds; the behaviour was driven in the running app (numbers below).

L-graph-104 (deep audit graph 2026-12-19, G-08): after Focus from a note's
panel the keyboard landed on <body> (`closeGraphPopup()` was passed no
`returnFocus`, and the click had already left the panel), and Escape did not
leave Focus mode: "Show all" was the only way out. Focus hands the keyboard to
the map, and the map's Escape unwinds one thing at a time: a trace, then a
selection, then Focus mode, then the map itself."""

import re
from pathlib import Path

from tests._js_scope import unwrapped
from tessellate.ai.help_chat import HELP_TOPICS

JS = Path(__file__).resolve().parents[1] / "frontend" / "js"
POPUP = (JS / "graph-popup-more.js").read_text(encoding="utf-8")
RENDER = unwrapped((JS / "graph-render.js").read_text(encoding="utf-8"))
HTML = (JS.parent / "index.html").read_text(encoding="utf-8")


def test_focus_from_the_panel_hands_the_keyboard_to_the_map():
    start = POPUP.index('key: "focus",')
    run = POPUP[start : POPUP.index("},\n    });", start)]
    assert "if (!(await closeGraphPopup(true))) return;" in run
    close = POPUP[POPUP.index("async function closeGraphPopup(") :]
    assert 'if (held) $("graph-box")?.focus({ preventScroll: true });' in close[: close.index("\n}\n")]


def test_escape_on_the_map_leaves_focus_mode_before_it_leaves_the_map():
    start = RENDER.index('if (event.key === "Escape") {\n      if (traceEscape())')
    body = RENDER[start : RENDER.index("\n  });", start)]
    order = [body.index("traceEscape()"), body.index("gcClearSelection(gcTab)"), body.index("graphFocusModeId"), body.index("box.blur()")]
    assert order == sorted(order)
    assert re.search(r"if \(graphFocusModeId\) \{\s*event\.preventDefault\(\);\s*graphExitFocus\(\);", body)


def test_the_help_says_so():
    body = next(topic["body"] for topic in HELP_TOPICS if topic["id"] == "graph")
    assert "and Show all, or Esc on the map, returns." in body
    assert "the chip by the count says which note." in body
