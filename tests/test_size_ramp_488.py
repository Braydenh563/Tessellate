"""Source text: heights are measured in a browser (graph legend 29 to 28 px, Packages head 14.72 to 16 px at 1440); this pins the rules (L-ui-modernisation-488)."""
from pathlib import Path

CSS = Path(__file__).resolve().parents[1] / "frontend" / "css"


def test_the_graph_legend_entry_sits_on_the_target_floor():
    rule = (CSS / "03-dashboard-widgets.css").read_text(encoding="utf-8").split("\n.legend-item {", 1)[1].split("}", 1)[0]
    assert "min-height: var(--target-min);" in rule and "padding: 0 var(--space-2);" in rule


def test_the_packages_head_is_the_pane_head_size():
    """The page has the pane title every other page has (it was a fold's own small head, resized by a rule of its own)."""
    html = (CSS.parent / "surfaces/settings.html").read_text(encoding="utf-8")
    head = html.split('data-dock-name="settings-extras"', 1)[0].rsplit("<div", 1)[1]
    assert "settings-pane-title" in head
