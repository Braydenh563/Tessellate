"""Source text: the skins are the canvas's tokens set on the box, read back by the canvas, which needs a browser to paint;
the source pins the wiring (L-graph-117, 118; GRAPH_PLAN decision 4.5). The painted ground and
the stars' sizes were measured with Playwright (CHANGELOG)."""
import re
from pathlib import Path

from tests.test_graph_options_more import HTML

CSS_DIR = Path(__file__).resolve().parents[1] / "frontend" / "css"
CSS = (CSS_DIR / "05-sidebars-themes.css").read_text()  # a colour file: colour literals live there
JS = "\n".join((CSS_DIR.parent / "js" / f).read_text() for f in ("graph.js", "graph-canvas.js", "graph-trace.js", "graph-canvas-legend.js", "graph-canvas-key.js"))


def test_skin_is_a_display_choice_with_three_looks():
    display = HTML[HTML.index('id="graph-display"'):HTML.index('id="graph-labels"')]
    select = display[display.index('id="graph-skin"'):display.index("</select>", display.index('id="graph-skin"'))]
    assert re.findall(r'<option value="(\w+)">', select) == ["plain", "sky", "sea"]
    assert "Skin has a night sky and a sea chart" in display, "the help card names both looks"


def test_each_skin_sets_the_tokens_the_canvas_reads():
    for skin in ("sky", "sea"):
        rule = re.search(r':root\[data-graph-skin="%s"\] :is\(#graph-box, #graph-pane-box\) canvas \{([^}]*)\}' % skin, CSS)
        assert rule and all(f"{token}:" in rule.group(1) for token in ("--card", "--ink", "--muted", "--accent"))
    assert 'skin: document.documentElement.dataset.graphSkin || ""' in JS
    assert "GC.gcSkinColour(colour, skin)" in JS


def test_night_sky_sizes_by_views_and_reset_puts_plain_back():
    assert '"graph-skin": "plain"' in JS
    assert 'const GRAPH_SIZE_RULES = ["connections", "length", "recency", "views", "none"]' in JS
    assert '<option value="views">Views</option>' in HTML
    assert 'views: "Bigger dot, opened more often"' in JS
    assert 'skin.value === "sky" && size && !graphLate.applying' in JS
