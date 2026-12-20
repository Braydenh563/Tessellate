"""Source text: the behaviour needs a browser, measured in the sweep noted below; this pins the code. L-whiteboard-120: a frame's children turn in the same frame as the frame.

Measured 2026-12-20 (frame plus a sticky, grip dragged in 12 steps, angles read each
animation frame): both read 0, 9, 18 ... 76 degrees together, and nothing moved in the
600 ms after release. The pin: the drag handler turns the carried set in the same call that
sets the frame's own transform, and no board item eases its transform.
"""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ITEMS = (ROOT / "frontend" / "js" / "whiteboard-items.js").read_text()
CSS = "".join(p.read_text() for p in (ROOT / "frontend" / "css").glob("*.css"))


def test_drag_turns_children_in_the_same_handler_as_the_frame():
    body = ITEMS.split("function objectRotateDrag()")[1].split('.on("end"')[0]
    assert body.index("el.style.transform = wbItemTransform(d)") < body.index("wbFrameTurnLive(d)")
    assert "requestAnimationFrame" not in body and "setTimeout" not in body


def test_board_items_do_not_ease_their_transform():
    for m in re.finditer(r"(?:(?<=[{}])|\A)([^{}]+)\{([^{}]*)\}", CSS):
        if re.search(r"\.wb-object|\.node-card", m.group(1)):
            assert not re.search(r"transition:[^;]*\btransform\b", m.group(2)), m.group(0)[:120]
