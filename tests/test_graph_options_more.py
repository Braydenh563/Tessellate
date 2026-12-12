"""Source text: the panel's fold order is markup and builder order, which needs a browser to see; the source pins it. L-graph-50: the map options panel's first screen is the View and the
actions; the six folds sit behind one closed "More"."""
import re
from pathlib import Path

HTML = (Path(__file__).resolve().parents[1] / "frontend" / "index.html").read_text()
PANEL = HTML[HTML.index('id="graph-options"'):HTML.index('id="graph-trace"')]


def test_more_fold_is_closed_and_holds_the_six_folds():
    m = re.search(r'<details[^>]*id="graph-more"[^>]*>', PANEL)
    assert m and " open" not in m.group(0)
    body = PANEL[m.end():PANEL.index("</details>\n          <!-- The panel's two actions")]
    for fold in ("graph-physics", "graph-toggle-group", "graph-display",
                 "graph-filter-section", "graph-temporal", "graph-groups-section"):
        assert fold in body, fold


def test_first_screen_keeps_the_view_pickers_and_reset():
    head = PANEL[:PANEL.index('id="graph-more"')]
    for ident in ("graph-layout", "graph-colour", "graph-size", "graph-trace-toggle", "graph-legend-toggle"):
        assert f'id="{ident}"' in head, ident
    assert 'id="graph-options-reset"' in PANEL[PANEL.index('id="graph-more"'):]
