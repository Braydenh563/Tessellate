"""Source text: heights are measured in a browser (graph legend 29 to 28 px, Packages head 14.72 to 16 px at 1440); this pins the rules (L-ui-modernisation-488)."""
from pathlib import Path

CSS = Path(__file__).resolve().parents[1] / "frontend" / "css"


def test_the_graph_legend_entry_sits_on_the_target_floor():
    rule = (CSS / "03-dashboard-widgets.css").read_text(encoding="utf-8").split("\n.legend-item {", 1)[1].split("}", 1)[0]
    assert "min-height: var(--target-min);" in rule and "padding: 0 var(--space-2);" in rule


def test_the_packages_head_is_the_pane_head_size():
    css = (CSS / "settings-controls-lazy.css").read_text(encoding="utf-8")
    assert "#settings-modal #settings-extras .fold-help-wrap > .settings-fold > summary > .help-head > .inline-h3 {\n  font-size: var(--text-body);" in css
