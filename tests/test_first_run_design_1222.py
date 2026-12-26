"""Source text: the first-run surfaces need a fresh notebook and a browser to draw, so the shapes seen there are pinned here.

The design pass of 2026-12-22 over the lock, the welcome card, the first steps and the tour. Seen before it at 1440 and
390: setup's two fields named only by placeholders, its error under the button it stops, "Welcome to Tessellate" on two
screens running, Make a recovery key as loud as Get started, and the tour's offer drawn across the tour on a phone."""
import re
from pathlib import Path

from tests._app_js import frontend_text

ROOT = Path(__file__).resolve().parents[1]
HTML = (ROOT / "frontend/index.html").read_text(encoding="utf-8")
CARD = HTML.split('id="lock-card"', 1)[1].split('id="lock-forgot-card"', 1)[0]
WELCOME = frontend_text("onboarding.js")
LAZY = (ROOT / "frontend/css/first-run-lazy.css").read_text(encoding="utf-8")


def test_setup_names_both_fields_in_labels_that_stay():
    for field, words in (("lock-password", "Choose a password"), ("lock-password-confirm", "Type it again")):
        assert re.search(rf'<label class="stacked-label[^"]*" for="{field}">{words}</label>', CARD), field
    #: The label is the name: an aria-label saying other words would hide it (WCAG 2.5.3).
    assert 'if (setupMode) Object.assign($("lock-password"), { ariaLabel: null, placeholder: "" });' in frontend_text("app.js")
    css = (ROOT / "frontend/css/01-forms-settings.css").read_text(encoding="utf-8")
    assert '.lock-overlay:not([data-mode="setup"]) .lock-label {' in css


def test_the_lock_error_is_read_before_the_button_it_stops():
    assert CARD.index('id="lock-weak"') < CARD.index('id="lock-error"') < CARD.index('id="lock-submit"')


def test_the_welcome_has_one_filled_button_and_its_own_title():
    assert 'title: "Your notebook is ready"' in WELCOME
    recovery = WELCOME.split("function recoveryButton() {", 1)[1].split("\n}\n", 1)[0]
    assert 'make.className = "ghost small";' in recovery and 'row.className = "onboarding-row"' in recovery
    footer = HTML.split("onboarding-footer", 1)[1].split("</div>", 1)[0]
    assert re.search(r'id="onboarding-skip" class="ghost small"', footer) and 'id="onboarding-next" class="small"' in footer


def test_the_welcome_waits_for_its_own_stylesheet():
    """Its rules left the boot sheets for the lazy one, so the card opens drawn, not bare."""
    body = WELCOME.split("async function showOnboarding() {", 1)[1].split("\n}\n", 1)[0]
    assert body.index('await lazyScript("/css/first-run-lazy.css")') < body.index('classList.remove("hidden")')
    for rule in (".onboarding-atlas-say {", ".onboarding-row {", "#onboarding-title {"):
        assert rule in LAZY, rule


def test_the_tour_puts_notices_away_as_it_opens():
    body = frontend_text("tour.js").split("function tourClearTheWay(step) {", 1)[1].split("\n}\n", 1)[0]
    assert 'if (!step) document.querySelectorAll("#toast-box .toast")' in body


def test_a_phone_is_not_told_a_key_chord():
    note = frontend_text("first-run.js").split("function writeNoteHint() {", 1)[1].split("\n}\n", 1)[0]
    assert 'matchMedia("(hover: hover)")' in note


def test_an_answered_welcome_is_kept_at_once():
    """Measured 2026-12-22: the notebook heard of it 15 seconds later, so a window closed before then asked again."""
    close = WELCOME.split("function closeOnboarding() {", 1)[1].split("\n}\n", 1)[0]
    assert close.index('prefs.set("tourDone", "1");') < close.index("flushUiState();")
    assert "keepalive: true" in frontend_text("ai-tools.js").split("function flushUiState() {", 1)[1].split("\n}\n", 1)[0]


def test_the_steps_are_rows_of_one_card_not_cards_in_it():
    """They were three filled tiles in a card, and each step's words were typed twice (the card's and the bell's)."""
    row = LAZY.split("\n.start-step {", 1)[1].split("}", 1)[0]
    assert "background: transparent;" in row and "border-top: 1px solid var(--divider);" in row
    steps = frontend_text("first-run.js")
    assert "getStartedSteps(state).map(" in steps and steps.count('"Write a note"') == 1


def test_the_welcome_does_not_repeat_the_setup_screen():
    """Setup's line says where the notes stay and what goes online; the card keeps it under its question."""
    text = re.search(r'text: "([^"]+)"', WELCOME).group(1)
    assert len(text.split()) <= 15 and "internet" not in text
    assert 'kept: "Your notes stay on this computer. It goes online only when you ask' in WELCOME
