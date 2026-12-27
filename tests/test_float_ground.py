"""Source text: the Glass sliders' effect is a computed alpha and blur, measured in the browser (the numbers are in the CHANGELOG line); this pins the rule that makes them.

L-ui-modernisation-461, 462. Before, sliders at minimum: Settings card alpha 1, its pane dock 1,
Appearance panel 0.55 with no blur (app text read through it and collided with its own).
"""
import re
from pathlib import Path

CSS = Path(__file__).resolve().parents[1] / "frontend" / "css"
GUARD = ':where(:root:not([data-glass="off"]):not([data-contrast="on"])) '

LAYER = "#settings-modal:not(.peeking) > .modal-card::before"
STUCK = ("#settings-modal .settings-section > .dock", "#settings-modal .settings-section > .pane-tabs-bar")


def test_settings_card_dock_and_panel_floor():
    """The ground scales with the slider but never below 8%, behind the blur slider, 6px at least (the owner, 2026-12-23: the clearest
    setting hid the background)."""
    css = (CSS / "settings-controls-lazy.css").read_text(encoding="utf-8")
    ground = re.search(r"\{\n  background: ([^;]*);\n  backdrop-filter: var\(--glass-filter-float\);\n\}\n([^{}]*)\{\n  --glass-filter-float: blur\(max\(var\(--glass-blur\), 6px\)\);\n\}", css)
    assert ground and "max(var(--glass-opacity), 0.08)" in ground.group(1)
    head = css[: ground.start()]
    for name in (LAYER, ".appearance-panel:not(.peeking)"):
        assert GUARD + name in head[head.rindex("/* Glass on:"):]
    # The window and the panel take the 6px floor; the two bars have a fuller ground and a harder blur (the next test).
    stuck = [body for names, body in re.findall(r"(?:(?<=[{}])|\A)([^{}]*)\{([^{}]*)\}", css) if all(GUARD + name in names for name in STUCK)]
    assert any("max(var(--glass-opacity), 0.94)" in body for body in stuck)
    for name in (LAYER, ".appearance-panel:not(.peeking)"):
        assert GUARD + name in ground.group(2)


def test_what_scrolls_under_settings_heading_and_tabs_is_smeared():
    """The owner, 2026-12-23: the section tabs were a solid bar on glass, and the page's words showed sharp through the
    heading. A blur inside a blurred box cannot smear what scrolls between them, so the window's own blur is on a
    layer behind its content, never on the card."""
    css = (CSS / "settings-controls-lazy.css").read_text(encoding="utf-8")
    for selectors, body in re.findall(r"(?:(?<=[{}])|\A)([^{}]*)\{([^{}]*)\}", css):
        if "#settings-modal > .modal-card" in selectors and "::before" not in selectors:
            assert "backdrop-filter" not in body.replace("backdrop-filter: none", "")
    for name in STUCK:
        last = [body for names, body in re.findall(r"(?:(?<=[{}])|\A)([^{}]*)\{([^{}]*)\}", css) if GUARD + name in names][-1]
        assert "--glass-filter-float: blur(max(var(--glass-blur), 16px))" in last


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


def test_a_light_window_keeps_more_ground_at_the_clearest_glass():
    """The owner, 2026-12-26: Settings labels were hard to read with both glass dials at their lowest. Measured in the light
    theme over the Notes page: 1.8:1 at the 8% floor, 4.5:1 or more at 72%; dark passes at 8% (5.5:1)."""
    css = (CSS / "settings-controls-lazy.css").read_text(encoding="utf-8")
    light = [names for names, body in re.findall(r"(?:(?<=[{}])|\A)([^{}]*)\{([^{}]*)\}", css) if "0.72" in body][0]
    assert 'data-mode="dark"' in light
    for name in (LAYER, ".appearance-panel:not(.peeking)"):
        assert name in light
    # What rows scroll under keeps more still, in both themes (the section tabs read 2.27:1 over a passing preview at 8%).
    stuck = [names for names, body in re.findall(r"(?:(?<=[{}])|\A)([^{}]*)\{([^{}]*)\}", css) if "max(var(--glass-opacity), 0.94)" in body][0]
    assert 'data-mode="dark"' not in stuck.split("*/")[-1]
    for name in (STUCK[0], STUCK[1], "#appearance-panel .settings-section > .pane-tabs-bar"):
        assert name in stuck
    assert "max(var(--glass-opacity), 0.72)" in css
    assert '.theme-card[aria-pressed="true"] > .theme-card-name' in css
