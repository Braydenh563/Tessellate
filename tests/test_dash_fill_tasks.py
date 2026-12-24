"""Source text: how the widgets yield between tasks and when the skeleton follows is the structure of frontend JS, which no runtime runs in pytest (a sweep measures the timing).

Each dashboard widget fills in its own task, and the skeleton follows without a timer read (L701).

Measured at 4x CPU on the 500-note budget notebook: the grid loop's continuation ran every widget's
render in one microtask checkpoint (renderDashboard resolve-promise 56 ms), and `dashSkeletonFollowTask`
read `grid.offsetTop` every 80 ms while the cards were dirtying layout (36 to 44 ms a read, each a
forced layout). These pin the structure under node, so a busy machine cannot skew them.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest
from tests._app_js import frontend_text

ROOT = Path(__file__).resolve().parents[1]
DASH = frontend_text("dashboard.js")


YIELD = DASH[DASH.index("mountWidgetBody.yield = "):].split("\n", 1)[0]


def _fn(name: str) -> str:
    start = DASH.index(f"function {name}(")
    return DASH[start : DASH.index("\n}\n", start) + 3]


def test_widgets_render_one_per_task() -> None:
    if not shutil.which("node"):
        pytest.skip("node is not installed")
    script = f"""
let task = 0;
globalThis.scheduler = {{ yield: () => new Promise((r) => setImmediate(() => {{ task++; r(); }})) }};
globalThis.showSkeletons = () => {{}};
globalThis.clearSkeletons = () => {{}};
globalThis.MutationObserver = class {{ observe() {{}} disconnect() {{}} }};
globalThis.smallButton = () => ({{}});
const WIDGET_STALL_MS = 20000;
{_fn("mountWidgetBody")}
{YIELD}
const body = () => ({{ isConnected: true, children: [], textContent: "drawn", querySelector: () => null, replaceChildren() {{}} }});
const at = [];
const widget = (n) => ({{ render: () => at.push([n, task]) }});
(async () => {{
  const all = [1, 2, 3, 4].map((n) => mountWidgetBody(widget(n), body()));
  const sync = at.length;
  await Promise.all(all);
  console.log(JSON.stringify({{ sync, at }}));
  process.exit(0);
}})();
"""
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30, check=True).stdout
    got = json.loads(out)
    assert got["sync"] == 0, "no render runs inside the loop that mounts the bodies"
    tasks = [t for _, t in got["at"]]
    assert len(set(tasks)) == len(tasks) == 4, f"each widget's render starts in its own task: {tasks}"


def test_the_grid_loop_and_fills_share_one_yield() -> None:
    assert "const dashYield = mountWidgetBody.yield;" in DASH.split("async function renderDashboard(", 1)[1]
    assert re.search(r"mountWidgetBody\.yield\(\)\s*\.then\(\(\) => widget\.render\(body\)\)", _fn("mountWidgetBody"))
    assert "Promise.resolve()\n    .then(() => widget.render(body))" not in DASH


def test_the_skeleton_follows_by_the_grids_observer_not_a_timer_read() -> None:
    body = DASH.split("function dashFillingSkeleton(", 1)[1].split("\nfunction dashFillingSkeletonDone", 1)[0]
    assert "dashSkeletonFollowTask" not in body and "setTimeout" not in body and "new ResizeObserver" not in body
    # The read is in a function the grid's own observer calls, after the frame's layout: it forces nothing.
    # L-ui-modernisation-396: the follow is a read and a write on the grid's job in the shared observer (prefs.js).
    assert "job.follow = {" in body and "grid.offsetTop" in body.split("read: () =>", 1)[1].split("write:", 1)[0]
    watch = _fn("watchDashWidgets")
    assert "dashSizeJob.follow?.read()" in watch and "dashSizeJob.follow?.write(follow)" in watch
    done = _fn("dashFillingSkeletonDone")
    assert "follow = null;" in done and "observeSize.stop(el, dashSizeJob)" in done


def test_sizing_uses_the_observers_heights_and_no_frame_hop() -> None:
    """L-world-class-620: the sizing callback read every card's rect after the fills had dirtied layout."""
    watch = _fn("watchDashWidgets")
    cb = watch.split("dashSizeJob.read = (entries) => {", 1)[1].split("\n  };", 1)[0]
    assert "sizeDashWidgets.heights.set(" in cb and "borderBoxSize" in cb
    assert "getBoundingClientRect" not in cb and "requestAnimationFrame" not in cb
    sizing = DASH.split("sizeDashWidgets.read = function", 1)[1].split("\n};\n", 1)[0]
    assert "known.get(card) ?? card.getBoundingClientRect().height" in sizing
    assert "sizeDashWidgets.heights = new WeakMap();" in DASH


def test_user_marks_are_drawn_one_holder_per_task() -> None:
    """L-world-class-354: every holder's face was drawn in one timer task (65 ms median at 4x, 5 runs)."""
    src = (ROOT / "frontend" / "js" / "chat-agent.js").read_text(encoding="utf-8")
    body = src.split("function paintUserMarks(", 1)[1].split("\n}\n", 1)[0]
    flat = " ".join(body.split())
    assert "for (const holder of holders)" not in flat, "all holders in one task"
    assert "setTimeout(() => drawHolder(i + 1))" in flat or "setTimeout(() => drawFrom(i + 1))" in flat


def test_the_loading_outline_scrolls_with_the_page() -> None:
    """L-ui-modernisation-402, the owner: "if I scroll on the dashboard while the skeleton loaders are
    still showing, they dont scroll and stay static on the screen while the page scrolls". The outline is
    placed against the grid's offset parent, which was `body`: the page that scrolls is `#tab-dashboard`
    (a `.tab-page`, `overflow: auto`), so a 300px scroll moved the grid 300px and the outline 0
    (`scratchpad/ui-sweeps/dashstay.js` phase three). The page is positioned, so it is the outline's
    containing block and the outline is inside what scrolls."""
    from tests._css_paths import sheets

    css = sheets("07-whiteboard-misc.css")
    rule = css[css.index("\n#tab-dashboard:not(.page-staying) {") :].split("}", 1)[0]
    assert "position: relative;" in rule
    body = _fn("dashFillingSkeleton")
    assert "const host = grid.offsetParent;" in body and 'host !== grid.parentElement' in body
