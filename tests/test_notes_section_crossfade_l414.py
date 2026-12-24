"""Source text: an animation's keyframes and the class that starts it are CSS and JS text; the fade was measured in Chromium at merge.

L414: a Notes sub-tab panel cross-fades, only on a switch inside Notes.

`@starting-style` cannot tell a section switch from the page arriving (the
page already fades, `.tab-page:not(.hidden)`), so `showNotesSection` marks the
page for a moment when the Notes tab is already on screen, and the panel's
fade is keyed on that mark.
"""

from pathlib import Path

from tests._app_js import frontend_text

NAV = frontend_text("navigation.js")
CSS = (Path(__file__).resolve().parents[1] / "frontend" / "css" / "05-sidebars-themes.css").read_text(encoding="utf-8")


def test_the_switch_fades_with_the_apps_one_fade():
    """2026-12-22: its own mark on the whole page (`section-switch`) and a second class gave way to `pageArrives.fade`."""
    body = NAV.split("function showNotesSection(", 1)[1].split("\n}\n", 1)[0]
    assert "if (fades) pageArrives.fade(arriving);" in body
    assert "section-switch" not in NAV + CSS and "section-arriving" not in NAV + CSS
