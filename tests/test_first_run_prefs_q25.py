"""Source text: L-chat-956, the welcome is one card, so the choices it once listed (writing style, week start, date order,
"before includes the day") live only in Settings, each a real preference the server takes; Skip stays on the card."""
from pathlib import Path

from tessellate.api.routes_settings import PreferencesBody

ROOT = Path(__file__).resolve().parents[1]
JS = (ROOT / "frontend/js/onboarding.js").read_text(encoding="utf-8")


def test_the_welcome_asks_no_preferences():
    for key in ("writing_style", "week_start", "date_order", "before_includes_day"):
        assert f'key: "{key}"' not in JS
        assert key in PreferencesBody.model_fields


def test_the_card_is_one_slide_and_skip_stays():
    assert "ONBOARDING_SLIDES" not in JS and "onboarding-back" not in (ROOT / "frontend/index.html").read_text(encoding="utf-8")
    assert 'id="onboarding-skip"' in (ROOT / "frontend/index.html").read_text(encoding="utf-8")


def test_each_choice_has_a_settings_row_too():
    html = (ROOT / "frontend/index.html").read_text(encoding="utf-8")
    for pid in ("pref-writing-style", "pref-week-start", "pref-date-order", "pref-before-includes-day"):
        assert f'id="{pid}"' in html
