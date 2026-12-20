"""Source text: the Logs list patches in a new record instead of rebuilding (L-general-1626).

`renderLogList` rebuilt up to 200 rows per record (149 ms a record at 4x, measured). The patch path may only run
when the list still is what was drawn, and every other path must drop that record of it; the timing is measured in the
app, so this pins the shape that keeps it correct.
"""

from __future__ import annotations

from pathlib import Path

JS = (Path(__file__).resolve().parents[1] / "frontend" / "js" / "settings-log.js").read_text(encoding="utf-8")
RENDER = JS[JS.index("function renderLogList()") :][:3200]
PATCH = JS[JS.index("function patchLogList(") : JS.index("function renderLogList()")]


def test_a_full_draw_forgets_what_was_drawn_and_the_patch_comes_first() -> None:
    assert RENDER.index("patchLogList(") < RENDER.index("list.replaceChildren()")
    assert RENDER.index("logDrawn = null") < RENDER.index("list.replaceChildren()")
    assert "!opening && !logWidening && patchLogList(" in RENDER, "an opening or a filling window rebuilds"


def test_the_patch_refuses_anything_but_a_window_that_moved_on() -> None:
    for guard in ("prev.sig !== sig", "prev.cap !== cap", "prev.earlier !== earlier", "list.children.length !== prev.records.length"):
        assert guard in PATCH, guard
    assert "prev.records[cut + i] !== windowRows[i]" in PATCH, "the kept rows must be the same records in the same order"
    assert "replaceChildren" not in PATCH, "a patch never rebuilds"


def test_a_window_still_filling_records_itself_only_when_whole() -> None:
    assert "if (!logWidening) logDrawn = whole" in JS and JS.count("logDrawn = whole;") == 3, "a window still filling is recorded when the last chunk lands"
