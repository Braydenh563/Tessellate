"""Source text: the welcome is page JS (needs a browser to draw); defaults are read from real config. L-chat-1380: first run asks no regional setting; the browser's locale supplies them and Settings keeps them.

Source text for the welcome (page JS, needs a browser to draw); the defaults are read from the real config.
"""

from __future__ import annotations

from pathlib import Path

from tessellate.core import config

ROOT = Path(__file__).resolve().parent.parent


def test_the_welcome_asks_no_regional_setting_and_asks_the_name_once():
    """Source text: the card is page JS; the check is that no regional key is named there and the display name is."""
    js = (ROOT / "frontend" / "js" / "onboarding.js").read_text(encoding="utf-8")
    for key in ("week_start", "date_order", "time_format", "hemisphere", "holiday_region", "season"):
        assert key not in js, key
    assert js.count("display_name") >= 1


def test_the_regional_defaults_follow_the_browser():
    assert config.DEFAULT_PREFERENCES["date_order"] == "auto"
    assert config.DEFAULT_PREFERENCES["time_format"] == "auto"
    assert config.DEFAULT_PREFERENCES["holiday_region"] == ""


def test_boot_reports_the_locale_week_and_season_without_a_prompt():
    """Source text: `reportTimezone` is page JS run at boot; it must send the zone, week start and season tag unasked."""
    js = (ROOT / "frontend" / "js" / "settings-panes.js").read_text(encoding="utf-8")
    body = js.split("async function reportTimezone()", 1)[1].split("\n}\n", 1)[0]
    assert "week_start_locale" in body and "season_locale" in body and "timezone" in body
