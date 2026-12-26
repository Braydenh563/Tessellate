"""Source text: the offer button and the Settings list are browser code; the app run on the row
measured them, and this keeps their wiring to the one preference and the setting's name (L-general-599)."""

from __future__ import annotations

from pathlib import Path

from tessellate.ai import sensitive_rules
from tests._app_js import frontend_text

ROOT = Path(__file__).resolve().parent.parent


def test_the_waits_line_names_the_switch_as_settings_words_it():
    """Source text: the line quotes the switch's label, so the two must stay the same words."""
    assert sensitive_rules.SETTING in (ROOT / "frontend" / "surfaces" / "settings.html").read_text(encoding="utf-8")


def test_the_saved_line_offers_the_rule_and_settings_lists_it():
    """Source text: the offer button and the Settings list are wired to the one preference."""
    line = frontend_text("capture-save.js")
    assert "held_sensitive?.offer" in line and "from now on" in line
    prefs = frontend_text("settings-prefs.js")
    assert "sensitive-rules" in prefs and "sensitive_filing" in prefs
