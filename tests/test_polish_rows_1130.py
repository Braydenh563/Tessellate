"""Pins for the 2026-11-30 polish rows (L-world-class-876, 877, 879; L-general-90, L-world-class-875): each is a measured layout fact kept in CSS or markup."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CSS = ROOT / "frontend" / "css"


def _css(name: str) -> str:
    return (CSS / name).read_text(encoding="utf-8")


def test_the_voice_hint_and_its_question_mark_share_one_hint_row() -> None:
    html = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    at = html.index('data-help-for="composer-voice-help"')
    assert 'class="muted setting-hint-row"' in html[at - 400 : at], "the ? sat on a line of its own at 960x540 at 2x"


def test_the_question_mark_centres_on_the_labels_last_line() -> None:
    css = _css("01-forms-settings.css")
    rule = css[css.index(".setting-hint-row > .graph-help-toggle {") :][:200]
    assert "align-self: flex-end" in rule and "1lh" in rule


def test_the_settings_nav_keeps_a_step_more_than_the_ring_under_its_last_button() -> None:
    css = _css("08-consistency.css")
    rule = css[css.index(".modal-nav {\n  padding-block") :][:120]
    assert "var(--ring-room) var(--space-2)" in rule, "scroll end rounds down: a ring-sized pad left the focus ring 0.3 to 0.6px short"


def test_over_phone_settings_a_toast_passes_presses_through_except_on_its_own_buttons() -> None:
    css = _css("01-forms-settings.css")
    at = css.index("body:has(#settings-modal:not(.hidden)) #toast-box > .toast {")
    assert "pointer-events: none" in css[at : at + 120]
    assert "#toast-box > .toast :is(button, a) {\n    pointer-events: auto;" in css
