"""Source text: gcWorldPoint must read a touch's own point, because d3.pointer gives NaN for a TouchEvent.

L-graph-35 (deep audit 2026-12-06 graph #3): on a touch screen a one-finger
drag that starts on a note panned the map (driven at 390x844: the note moved
0, the camera 77 px). `d3.pointer` follows `sourceEvent` to the TouchEvent and
reads its `clientX`, which a TouchEvent does not have, so the zoom filter and
the drag subject both found no note under the finger. The helper is run here
with d3.pointer's own rule (follow sourceEvent, then clientX minus the box).
"""

import json
import shutil
import subprocess

import pytest

from tests._app_js import frontend_text

NODE = shutil.which("node")

D3 = (
    "const d3 = { zoomIdentity: { invert: (p) => p }, pointer(event, target) {"
    " while (event.sourceEvent) event = event.sourceEvent;"
    " const r = target.getBoundingClientRect(); return [event.clientX - r.left, event.clientY - r.top]; } };"
)


def _run(event_js: str):
    src = frontend_text("graph-canvas-pointer.js")
    start = src.index("function gcWorldPoint(")
    body = src[start : src.index("\n}\n", start)] + "\n}"
    script = (
        D3
        + "const s = { canvas: { clientLeft: 0, clientTop: 0, getBoundingClientRect: () => ({ left: 10, top: 20 }) }, transform: null };"
        + "const gcTab = s;\n"
        + body
        + f"\nconsole.log(JSON.stringify(gcWorldPoint({event_js}, s)));"
    )
    out = subprocess.run([NODE, "-e", script], capture_output=True, text=True)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


@pytest.mark.skipif(NODE is None, reason="node is not installed")
def test_a_touch_start_gives_the_finger_point():
    touch = "{ type: 'touchstart', touches: [{ clientX: 110, clientY: 220 }], changedTouches: [{ clientX: 110, clientY: 220 }] }"
    assert _run(touch) == [100, 200]


@pytest.mark.skipif(NODE is None, reason="node is not installed")
def test_a_drag_event_over_a_touch_gives_the_finger_point():
    drag = "{ type: 'beforestart', sourceEvent: { type: 'touchstart', changedTouches: [{ clientX: 60, clientY: 70 }] } }"
    assert _run(drag) == [50, 50]


@pytest.mark.skipif(NODE is None, reason="node is not installed")
def test_a_mouse_event_is_unchanged():
    assert _run("{ type: 'mousedown', clientX: 15, clientY: 25 }") == [5, 5]


def test_fingers_work_on_a_touch_screen_connected_after_the_app_opened():
    """d3's default `touchable` asks the element it binds to: with no touch screen at load it never listened for a finger, so the
    graph would not pinch (L-world-class-1018; measured by scratchpad/ui-sweeps/latetouch.js: 0.49 to 0.49, now 0.49 to 1.91)."""
    from pathlib import Path

    root = Path(__file__).resolve().parents[1] / "frontend"
    assert '"ontouchstart"in this' in (root / "vendor" / "d3.v7.min.js").read_text(encoding="utf-8")
    for surface in ("graph-canvas-pointer.js", "whiteboard.js"):  # d3 asks as it binds, so once per bundle, at load
        lines = (root / "js" / surface).read_text(encoding="utf-8").splitlines()
        assert "Element.prototype.ontouchstart ??= null;" in [line.strip() for line in lines], surface
