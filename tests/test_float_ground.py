"""Source text: the Glass sliders' effect is a computed alpha and blur, measured in the browser (the numbers are in the CHANGELOG line); this pins the rule that makes them.

L-ui-modernisation-461, 462. Before, sliders at minimum: Settings card alpha 1, its pane dock 1,
Appearance panel 0.55 with no blur (app text read through it and collided with its own).
"""
import re
from pathlib import Path

CSS = Path(__file__).resolve().parents[1] / "frontend" / "css"
GUARD = ':where(:root:not([data-glass="off"]):not([data-contrast="on"])) '


def test_settings_card_dock_and_panel_floor():
    """The ground scales with the slider but never below 15%, behind the blur slider, 10px at least (the owner, 2026-12-23: the clearest
    setting hid the background)."""
    css = (CSS / "settings-controls-lazy.css").read_text(encoding="utf-8")
    ground = re.search(r"\{\n  --glass-filter-clear: blur\(max\(var\(--glass-blur\), 10px\)\);\n  background: ([^;]*);\n  backdrop-filter: var\(--glass-filter-clear\);", css)
    assert ground and "max(var(--glass-opacity), 0.15)" in ground.group(1)
    head = css[: ground.start()]
    for name in ("#settings-modal > .modal-card", "#settings-modal .settings-section > .dock", ".appearance-panel:not(.peeking)"):
        assert GUARD + name in head[head.rindex("/* Glass on:"):]


def test_glass_off_list_carries_both_surfaces():
    """Both blurred surfaces are on the glass-off list, so Performance mode strips the blur."""
    widgets = (CSS / "03-dashboard-widgets.css").read_text(encoding="utf-8")
    assert 'data-glass="off"] .appearance-panel,' in widgets
    assert 'data-glass="off"] #settings-modal,' in widgets


def test_the_chat_dock_and_the_map_dock_follow_the_glass_slider() -> None:
    """L-ui-modernisation-464: both docks mix their ground by the slider with a 0.3 floor."""
    root = Path(__file__).resolve().parents[1] / "frontend" / "css"
    chat = (root / "04-chat-dock-appearance.css").read_text(encoding="utf-8")
    graph = (root / "graph-lazy.css").read_text(encoding="utf-8")
    floor = "calc(max(var(--glass-opacity), 0.3) * 55%)"
    assert floor in chat and floor in graph
