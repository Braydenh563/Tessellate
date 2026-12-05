"""L451: the recovery offer is a slide of the welcome card, so a person who reads the welcome meets two first-run
acts (the card, the key they asked for), not three. A welcome skipped from its first card still gets the dialog.

Reads source text because the welcome card is built in `onboarding.js` from browser globals; the text pins the call sites that a first-run sweep drove.
"""
from pathlib import Path

JS = Path(__file__).resolve().parents[1] / "frontend" / "js"
onboarding = (JS / "onboarding.js").read_text()
recovery = (JS / "account-recovery.js").read_text()


def test_the_slide_is_present_only_while_a_setup_password_waits():
    assert 'title: "A recovery key"' in onboarding and "recovery: true" in onboarding
    show = onboarding.split("function showOnboarding() {", 1)[1].split("\n  }\n", 1)[0]
    assert "ONBOARDING_SLIDES.splice(at, 1)" in show  # taken out on every open, so a replay has none
    assert "window.offerRecoveryKey?.pending?.password" in show and "splice(2, 0, RECOVERY_SLIDE)" in show


def test_the_slide_makes_the_key_with_the_waiting_password_and_drops_it():
    body = onboarding.split("onboardingRun.renderRecovery = () => {", 1)[1].split("\n  };\n", 1)[0]
    assert "pending.visited = true" in body
    assert '"/auth/recovery-key"' in body and "current_password: pending.password" in body
    assert 'pending.password = ""' in body and "showRecoveryKey(body.recovery_key)" in body


def test_a_visited_slide_ends_the_recovery_turn_without_a_dialog_and_a_skip_still_asks():
    turn = recovery.split("async function offerRecoveryKey(password) {", 1)[1].split("offerRecoveryKey.pending", 1)[0]
    assert "pending.visited ? \"\" : pending.password" in turn
    assert "if (word) await showRecoveryOffer(word)" in turn
    assert 'Object.assign(pending, { password: "", visited: false })' in turn
