"""L441: the attach-image button wears the control radius, not the 999px pill
that the chat tool-group rule gives its buttons (measured 999px vs 4.8px at 390).

Reads source text because the radius is a CSS rule that only a browser cascade resolves.
"""

from __future__ import annotations

import re
from pathlib import Path

CSS = (Path(__file__).resolve().parents[1] / "frontend/css/04-chat-dock-appearance.css").read_text()


def test_attach_image_uses_the_control_radius():
    m = re.search(r"\.chat-dock-controls #attach-image \{([^}]*)\}", CSS)
    assert m and "border-radius: var(--radius-md)" in m.group(1)
