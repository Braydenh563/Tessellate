"""Source text: the welcome card is built in `onboarding.js` from browser globals; the text pins the call sites that a first-run sweep drove.

L451 made the recovery offer a slide of the welcome; L-chat-956 (the owner's audit 2026-12-20) folded the welcome to
one card, so it is a button on that card, present while a first run has no key. A welcome skipped
without the button still gets the dialog.
"""
from pathlib import Path

JS = Path(__file__).resolve().parents[1] / "frontend" / "js"
onboarding = (JS / "onboarding.js").read_text()
recovery = (JS / "account-recovery.js").read_text()


def test_the_button_is_present_only_while_a_setup_has_no_key():
    body = onboarding.split("function recoveryButton() {", 1)[1].split("\n  }\n", 1)[0]
    assert "window.offerRecoveryKey?.pending" in body and "if (!pending.password && !onboardingRun.keyless) return null;" in body
    assert 'make.textContent = "Make a recovery key"' in body


def test_the_button_makes_the_key_with_the_waiting_password_and_drops_it():
    body = onboarding.split("function recoveryButton() {", 1)[1].split("\n  }\n", 1)[0]
    #: Drawn is offered: the sheet says so as it is drawn, the first-steps card when its turn ends (2026-12-26).
    for name in ("function renderOnboardingSlide() {", "async function welcomedInPlace() {"):
        assert "window.offerRecoveryKey.pending.visited = true" in onboarding.split(name, 1)[1].split("\n  }\n", 1)[0]
    assert 'pending.password = ""' in body and "await recoveryKey(pending)" in body and "showRecoveryKey(key)" in body
    made = onboarding.split("async function recoveryKey(", 1)[1].split("\n  }\n", 1)[0]
    assert '"/auth/recovery-key"' in made and "current_password: password" in made
    #: After a reload no password waits, so it is asked for (blind test 2026-12-22: the offer had vanished).
    assert "offerRecoveryKey.ask()" in made


def test_a_visited_card_ends_the_recovery_turn_without_a_dialog_and_a_skip_still_asks():
    turn = recovery.split("async function offerRecoveryKey(password) {", 1)[1].split("offerRecoveryKey.pending", 1)[0]
    assert "pending.visited ? \"\" : pending.password" in turn
    assert "if (word) await showRecoveryOffer(word)" in turn
    assert 'Object.assign(pending, { password: "", visited: false })' in turn
