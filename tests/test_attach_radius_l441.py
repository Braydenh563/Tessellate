"""Source text: the radius is a CSS rule that only a browser cascade resolves.

L441: the upload row wears the control radius, not the 999px pill that the chat
row's rule gives its buttons. It is the first row of Attach's panel since the
row kept one Attach button, so it is a list row's shape: full width, control radius.
"""

from __future__ import annotations

import re
from pathlib import Path

CSS = (Path(__file__).resolve().parents[1] / "frontend/css/04-chat-dock-appearance.css").read_text()


def test_attach_image_uses_the_control_radius():
    m = re.search(r"\.note-picker-upload \{([^}]*)\}", CSS)
    assert m and "border-radius" not in m.group(1), "a ghost button's own radius (01), never the row's pill"
    html = (Path(__file__).resolve().parents[1] / "frontend/surfaces/chat.html").read_text()
    assert re.search(r'<button id="attach-image"[^>]*class="ghost note-picker-upload"', html)
