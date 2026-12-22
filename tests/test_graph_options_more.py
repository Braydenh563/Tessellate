"""Source text: the panel's fold order is markup, which needs a browser to see; the source pins it. The map
options open on the View; the sections under it are folds of one rank, closed, in the order you reach for them.
They sat behind one more fold, "More", once (L-graph-50): every setting was then two presses away, and the
panel closed now stands 446px at 1440x900, inside its 547px cap, without it."""
import re

from tests._app_js import index_html_text

HTML = index_html_text()
PANEL = HTML[HTML.index('id="graph-options"'):HTML.index('id="graph-trace"')]
FOLDS = ["graph-toggle-group", "graph-filter-section", "graph-groups-section", "graph-display", "graph-physics"]


def test_the_folds_are_closed_side_by_side_and_in_order():
    folds = re.findall(r'<details\b[^>]*>', PANEL)
    assert [re.search(r'id="([^"]+)"', tag).group(1) for tag in folds] == FOLDS
    assert not any(re.search(r"\sopen\b", tag) for tag in folds)
    depth = 0
    for tag in re.findall(r"</?details\b", re.sub(r"<!--.*?-->", "", PANEL, flags=re.S)):
        depth += -1 if tag.startswith("</") else 1
        assert depth <= 1, "a fold inside a fold"


def test_first_screen_keeps_the_view_pickers_and_reset():
    head = PANEL[:PANEL.index(f'id="{FOLDS[0]}"')]
    for ident in ("graph-layout", "graph-colour", "graph-size", "graph-trace-toggle", "graph-legend-toggle"):
        assert f'id="{ident}"' in head, ident
    assert 'id="graph-options-reset"' in PANEL[PANEL.index(f'id="{FOLDS[-1]}"'):]


def test_a_filter_row_with_nothing_in_it_is_not_drawn():
    """The head goes with its chips; "No link has a kind yet." under a line on how to press one was two
    sentences about nothing."""
    from tests._js_scope import canvas_text

    body = canvas_text()
    body = body[body.index("function gcRenderFilterChips("):]
    assert 'part.classList.toggle("hidden", !row.childElementCount)' in body[: body.index("\n}\n")]
