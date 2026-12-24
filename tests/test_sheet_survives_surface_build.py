"""Source text: a surface build must not shut a sheet the user already opened.

`initResizableSidebars` re-runs its wire (and `applySidebarSheetMode`) for every
lazy surface build. The stacked branch closed every sidebar sheet each time, so
the documents surface building late on a slow runner closed the sheet the phone
opener had just opened (phonedocs.js failed on CI about half the runs). The
sheet closes on arrival into the stacked band only, when `deskCollapsed` is not
yet recorded.
"""

from pathlib import Path

JS = (Path(__file__).resolve().parent.parent / "frontend" / "js" / "sidebar-resize.js").read_text(encoding="utf-8")


def test_stacked_mode_closes_the_sheet_only_on_arrival():
    start = JS.index("function applySidebarSheetMode(stacked)")
    body = JS[start : JS.index("} else {", start)]
    assert "const entering = aside.dataset.deskCollapsed === undefined;" in body
    assert "if (entering) setSidebarSheet(aside, false);" in body
    assert "\n        setSidebarSheet(aside, false);" not in body
