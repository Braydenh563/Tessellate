"""INBOX 1516 (a): a category colour chosen redraws the dashboard and the map
without asking the layout engine whether they are showing.

`loadCategories` (notes-list-view.js) dispatches synchronously inside the
categories fetch's continuation; the listeners asked `checkVisibility()`, which
flushes layout the sidebar rewrite had just dirtied: 10 to 28 ms on the
dashboard at 1x (measured with a dirtied layout, 6 runs), 0.02 ms by the page's
`hidden` class. The redraw itself waits two frames (`afterFrames`).
"""

from tests._app_js import frontend_text


def _listener(js: str) -> str:
    start = js.index('document.addEventListener("categorycolours"')
    return js[start : js.index("});", start)]


def test_the_dashboard_asks_its_page_class_and_redraws_after_the_frames():
    body = _listener(frontend_text("dashboard.js"))
    assert 'classList.contains("hidden")' in body and "afterFrames(renderDashboard.recolour)" in body
    assert "checkVisibility" not in body


def test_the_graph_asks_its_page_class_and_redraws_after_the_frames():
    body = _listener(frontend_text("graph.js"))
    assert 'getElementById("tab-graph")' in body and "afterFrames(renderGraph)" in body
    assert "checkVisibility" not in body


def test_the_dashboard_waits_for_its_first_draw_before_a_colour_redraws_it():
    """L603: categories load while the opening render is on its way, and a second
    full render 80 ms later threw the first away (every widget fetched and built
    twice at boot). Counted by its guard; the boot sweep measured the renders."""
    body = _listener(frontend_text("dashboard.js"))
    assert body.index("window.dashSettled") < body.index("afterFrames(renderDashboard.recolour)")


def test_a_widget_that_paints_colours_waits_for_them_and_is_drawn_once():
    """L-general-8553: at 5,000 notes the constellation, the pie and the list were drawn at 0.7 s in the wrong colours and
    again at 2.2 s, 28 ms of script each time for the sky alone. Run as the page runs it: which came first decides."""
    import json
    import shutil
    import subprocess

    import pytest

    node = shutil.which("node")
    if node is None:
        pytest.skip("node is not installed")
    source = frontend_text("dashboard.js")
    start = source.index("renderDashboard.coloured = async")
    coloured = source[start : source.index("\n};", start) + 3]
    ran = subprocess.run([node, "-e", f"""
        const PAGE_LATE_MS = 40;
        const heard = [];
        const document = {{ addEventListener: (_, run) => heard.push(run) }};
        const window = {{ dashSettled: Promise.resolve() }};
        const $ = () => ({{ classList: {{ contains: () => false }} }});
        async function run(slow) {{
          let landed, again = 0, drawn = 0;
          const afterFrames = (what) => what();
          const loadCategories = {{ first: new Promise((r) => (landed = r)) }};
          const renderDashboard = {{ recolour: () => again++ }};
          eval({json.dumps(coloured + _listener(source) + "})")});
          const widget = renderDashboard.coloured().then(() => drawn++);
          await new Promise((r) => setTimeout(r, slow ? 80 : 5));
          const before = drawn;
          heard.pop()();
          landed();
          await widget;
          return [before, drawn, again];
        }}
        (async () => console.log(JSON.stringify([await run(false), await run(true)])))();
    """], capture_output=True, text=True, timeout=30)
    assert ran.returncode == 0, ran.stderr
    in_time, too_late = json.loads(ran.stdout)
    assert in_time == [0, 1, 0], "waits, is drawn once, and is not drawn again"
    assert too_late == [1, 1, 1], "a list that is late leaves the page drawn, and repainted when it comes"
