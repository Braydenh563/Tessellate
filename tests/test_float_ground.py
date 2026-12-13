"""Source text: the Glass sliders' effect is a computed alpha and blur, measured in the browser (the numbers are in the CHANGELOG line); this pins the rule that makes them.

L-ui-modernisation-461, 462. Before, sliders at minimum: Settings card alpha 1, its pane dock 1,
Appearance panel 0.55 with no blur (app text read through it and collided with its own).
"""
import re
from pathlib import Path

CSS = Path(__file__).resolve().parents[1] / "frontend" / "css"
GUARD = ':where(:root:not([data-glass="off"]):not([data-contrast="on"])) '


def test_settings_card_dock_and_panel_floor():
    """The ground scales with the slider but never below 30%, behind a fixed 12px blur."""
    css = (CSS / "settings-controls-lazy.css").read_text(encoding="utf-8")
    ground = re.search(r"\{\n  --glass-filter-clear: blur\(12px\);\n  background: ([^;]*);\n  backdrop-filter: var\(--glass-filter-clear\);", css)
    assert ground and "max(var(--glass-opacity), 0.3)" in ground.group(1)
    head = css[: ground.start()]
    for name in ("#settings-modal > .modal-card", "#settings-modal .settings-section > .dock", ".appearance-panel:not(.peeking)"):
        assert GUARD + name in head[head.rindex("/* Glass on:"):]


def test_glass_off_list_carries_both_surfaces():
    """Both blurred surfaces are on the glass-off list, so Performance mode strips the blur."""
    widgets = (CSS / "03-dashboard-widgets.css").read_text(encoding="utf-8")
    assert 'data-glass="off"] .appearance-panel,' in widgets
    assert 'data-glass="off"] #settings-modal,' in widgets
