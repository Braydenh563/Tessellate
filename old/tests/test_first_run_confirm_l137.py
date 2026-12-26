"""Source text: the confirm box's markup, wiring and style are checked as text beside the driven route refusal, because the first-run screen needs a fresh data dir and a browser to show.

The first-run password is typed twice (L-general-137).

A typo at setup sealed the notebook behind a password nobody knew, before any recovery key existed, while
Change password and the forgot card both ask twice. The lock card gains one field, shown in setup mode only,
with Change password's wording ("Type it again", "The two passwords don't match.").
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HTML = (ROOT / "frontend" / "index.html").read_text()
WIRING = (ROOT / "frontend" / "js" / "settings-wiring.js").read_text()
CSS = (ROOT / "frontend" / "css" / "01-forms-settings.css").read_text()


def test_the_lock_card_has_a_confirmation_field_for_setup_only():
    card = HTML.split('id="lock-card"', 1)[1].split('id="lock-submit"', 1)[0]
    assert 'id="lock-password-confirm" type="password"' in card
    assert 'autocomplete="new-password"' in card.split('id="lock-password-confirm"', 1)[1].split(">", 1)[0]
    assert card.index('id="lock-password"') < card.index('id="lock-password-confirm"') < card.index('id="lock-setup-note"')
    assert '.lock-overlay:not([data-mode="setup"]) .lock-confirm' in CSS


def test_setup_refuses_a_mismatch_before_any_request_and_the_toggle_shows_both():
    body = WIRING.split("async function submitLockForm() {", 1)[1].split("\n}\n", 1)[0]
    mismatch = body.index("The two passwords don't match.")
    assert mismatch < body.index("lockRequest(")
    assert 'mode === "setup" && $("lock-password-confirm").value !== password' in body
    assert '$("lock-password-confirm").type = field.type' in WIRING
    assert '$("lock-password-confirm").value = ""' in WIRING.split("function lockOpened(", 1)[1].split("\n}\n", 1)[0]
