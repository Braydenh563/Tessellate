"""A widget that starts wide must be able to go narrow (the heatmap's Narrow
button once saved an empty list that read as "never chosen")."""

import re
from tests._app_js import frontend_text

JS = frontend_text("dashboard.js")


def test_every_default_wide_widget_is_a_real_widget_shown_by_default():
    wide = re.search(r"const DASH_DEFAULT_WIDE = \[([^\]]*)\]", JS).group(1)
    shown = re.search(r"const DASH_DEFAULT_SHOWN = \[([^\]]*)\]", JS, re.S).group(1)
    for name in re.findall(r'"([\w-]+)"', wide):
        assert f'  {name}: {{' in JS or f'"{name}": {{' in JS, name
        assert f'"{name}"' in shown, f"{name} starts wide but is not shown by default"


def test_narrowing_is_remembered_so_the_default_does_not_come_back():
    toggle = JS.split("async function toggleDashWidgetWide", 1)[1].split("\n}\n", 1)[0]
    assert "next.narrow" in toggle
    assert ".filter((n) => !(saved.narrow || []).includes(n))" in JS


def test_a_fresh_dashboard_is_art_today_recent_and_due():
    """L-ui-modernisation-511 (owner 2026-12-21): the default layout is the constellation (wide), the digest (today),
    Recently added and Reminders (due); it was eleven widgets, the display-only ones (stats, streak, pace) behind
    Customise since L-world-class-121. A saved layout is untouched (`dashLayout` reads it first)."""
    shown = re.search(r"const DASH_DEFAULT_SHOWN = \[([^\]]*)\]", JS, re.S).group(1)
    assert re.findall(r'"([\w-]+)"', shown) == ["art", "digest", "recent-notes", "reminders"]
    assert "fresh ? DASH_DEFAULT_SHOWN : saved.order" in JS
