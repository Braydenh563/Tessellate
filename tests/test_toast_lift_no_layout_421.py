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
