"""Source text: these read the shipped markup and scripts, whose effect needs a
browser this suite does not run; the numbers measured in the app are in the
commit bodies (graph audit 2026-12-06, L-graph-41 to 51)."""

from __future__ import annotations

from pathlib import Path

from tests._js_scope import canvas_text

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "frontend" / "js"
CANVAS = canvas_text()


def _read(name: str) -> str:
    return (JS / name).read_text(encoding="utf-8")


def _body(text: str, start: str, end: str = "\n  }\n") -> str:
    at = text.index(start)
    return text[at : text.index(end, at)]


def test_stats_count_what_the_filters_leave_not_what_a_layout_draws() -> None:
    """L-graph-41, 42: the notebook's notes and lines as filtered, tags excluded."""
    stats = _body(_read("graph-canvas-legend.js"), "function graphRenderStats")
    assert "GC.gcIsNote(n) && GC.gcVisibleAtTime(n, s)" in stats
    assert "filed under a category" not in stats
    render = _read("graph-canvas-render.js")
    assert "graphRenderStats({ nodes: visibleNodes, edges: visibleEdges }" in render
    assert "graphRenderStats({ nodes: [], edges: [] }" in render
    assert "graphRestat(s);" in render


def test_time_filter_is_named_valued_and_announced() -> None:
    """L-graph-43."""
    html = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    assert '<label for="graph-time-slider">Show up to</label>' in html
    assert 'id="graph-time-label" class="muted text-sm graph-time-label" aria-live="polite"' in html
    assert 'slider.setAttribute("aria-valuetext"' in _read("graph-canvas-legend.js")
    pane = _read("graph-canvas-pane.js")
    assert 'button.setAttribute("aria-label", button.title);' in pane
    assert '"aria-live", on ? "off" : "polite"' in pane


def test_a_show_switch_with_nothing_to_add_says_so() -> None:
    """L-graph-45."""
    text = _read("graph-canvas-legend.js")
    for switch in ("similarity", "entities", "documents", "maps", "attachments", "unresolved"):
        assert f'"graph-{switch}":' in text
    assert "event.isTrusted && box.checked" in text
    graph = _read("graph.js")
    for switch in ("graph-similarity", "graph-entities", "graph-documents", "graph-maps"):
        assert f'$("{switch}")' in graph and "graphShowSwitched" in graph


def test_small_keyboard_and_state_gaps() -> None:
    """L-graph-47."""
    assert 'setAttribute("aria-pressed", String(open))' in _read("graph-layout.js")
    pointer = _read("graph-canvas-pointer.js")
    assert (
        'setAttribute("aria-disabled"' in pointer and "gcZoomLimits(event.transform.k, " in pointer
    )
    assert 'announce(node.fx != null ? "Pinned.' in pointer
    assert 'document.getElementById("graph-box")?.focus();' in _read("graph.js")
    assert 'announce("Selection cleared.")' in _read("graph-canvas-select.js")
    assert "gcClearSelection(gcTab)" in _read("graph-render.js")


def test_per_event_scans_are_lookups() -> None:
    """L-graph-49: no walk of every line or note per pointer move or name."""
    pointer = _read("graph-canvas-pointer.js")
    walk = _body(pointer, "function gcEdgeAtWorld")
    assert "for (const edge of s.edges)" not in walk and "gcEdgeGrid(s)" in walk
    overlays = _read("graph-canvas-overlays.js")
    label = _body(overlays, "function gcLabelText")
    assert ".some(" not in label and "dupTwinKeys" in label


def test_cut_names_that_read_alike_keep_their_ends() -> None:
    """L-graph-51."""
    overlays = _read("graph-canvas-overlays.js")
    assert "function gcLabelTail" in overlays and "gcLabelTail(text, cut, limit, s)" in overlays


def test_cut_names_with_one_prefix_are_told_apart_by_their_tails() -> None:
    from tests.test_graph_label_clarity import _function, _run

    script = (
        "const GC_LABEL_FULL = 80; const gcKeyboardId = () => null;\n"
        "const clipText = (t, n) => (t.length > n ? t.slice(0, n - 1) + '…' : t);\n"
        "const GC_LABEL_SMALL_WORDS = new Set(); const GC_LABEL_NARROW_W = 0; const GC_LABEL_NARROW_CUT = 14;\n"
        "const GC_LABEL_ALL_MAX = 99999; const GC_LABEL_ZOOM = 1;\n"
        + _function(CANVAS, "gcLabelCut")
        + _function(CANVAS, "gcLabelTail")
        + _function(CANVAS, "gcTreeReach")
        + _function(CANVAS, "gcLabelText")
        + """
const mk = (id, preview) => ({ id, preview, category: "Work" });
const nodes = [mk(1, "Weekly review of the whole team plan 12"), mk(2, "Weekly review of the whole team plan 13"), mk(3, "Standup notes for the week ahead of us all")];
const s = { tree: null, hoveredId: null, adj: new Map(), dupTitles: new Set(), dims: { w: 1000 }, nodes };
console.log(JSON.stringify(nodes.map((n) => gcLabelText(n, s))));
"""
    )
    a, b, c = _run(script)
    assert a != b and a.endswith("12") and b.endswith("13")
    assert c.endswith("…") and not c[-1].isdigit()
