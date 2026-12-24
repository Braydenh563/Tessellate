"""Source text: a forced layout read is a timing cost no unit test can observe; the guard that skips it is checked here.

L-ui-modernisation-421: a tab switch forced a layout in `toastLift`.

The phone-width test ran after a rect read, and the graph's toast clearance
read the legend row's rect on every tab even with the graph hidden.
"""

from pathlib import Path

from tests._app_js import app_js_text

ROOT = Path(__file__).resolve().parents[1]


def test_the_width_test_comes_before_any_rect_read():
    text = app_js_text()
    assert "if (innerWidth >= 600 || !box?.children.length || !foot?.getClientRects().length) return;" in text


def test_the_graph_clearance_reads_nothing_off_its_tab():
    text = (ROOT / "frontend" / "js" / "graph-minimap.js").read_text(encoding="utf-8")
    assert 'const write = () => apply(row.closest(".tab-page.hidden") ? 0 : read());' in text


def test_a_tab_press_leaves_the_graph_lift_to_its_observer():
    """The owner's lag log, 2026-12-13: `#tab-btn-graph.onclick` 36ms, 29 to 36ms of it forced at 4x.

    `revealTab` ran the graph's `_keepClear`, whose legend-row rect read laid the arriving Graph
    page out inside the click. The row's own size observer (`watchGraphPopupSize`) reports as its
    page shows or hides and places the lift then, so a tab press neither resets nor reads it.
    """
    import json
    import shutil
    import subprocess

    from tests._app_js import frontend_text

    assert "toastLift(true)" in frontend_text("navigation.js")
    node = shutil.which("node")
    if node is None:
        return
    src = frontend_text("status.js")
    start = src.index("function toastLift(")
    body = src[start : src.index("\n}\n", start)] + "\n}"
    script = (
        "const $ = () => box; const innerWidth = 1440; const innerHeight = 900;"
        "const order = []; const box = { children: [{}], style: { removeProperty: () => order.push('reset'), setProperty() {} },"
        " _keepClear: () => order.push('graph') };"
        "const document = { querySelector: () => null };\n"
        + body
        + "\ntoastLift(true); const tab = order.splice(0); toastLift(); console.log(JSON.stringify([tab, order]));"
    )
    out = subprocess.run([node, "-e", script], capture_output=True, text=True)
    assert out.returncode == 0, out.stderr
    assert json.loads(out.stdout) == [[], ["reset", "graph"]]


def test_wiring_the_graph_clearance_reads_no_rect():
    """L-general-1107: the lazy graph bundle's top-level call read the legend row's rect as the page showed (127ms forced at 4x)."""
    text = (ROOT / "frontend" / "js" / "graph-minimap.js").read_text(encoding="utf-8")
    body = text[text.index("function initGraphToastClearance()") :]
    body = body[: body.index("\n}\n")]
    tail = body[body.index("onViewportResize({ read, write: apply })") :]
    assert 'if (row.closest(".tab-page.hidden")) apply(0);' in tail
    assert "write();" not in tail
