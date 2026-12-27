"""Source text: L-chat-956, the owner's first-run audit (2026-12-20): password, four slides, a tour and a checklist
stood before the first note. The welcome is now one card (what it is, where notes live, the name, the recovery key
button) and the tour is offered, never started. The card is built from browser globals, so the text pins the paths."""
from pathlib import Path

from tests._app_js import frontend_text

ROOT = Path(__file__).resolve().parents[1]


def test_the_welcome_is_one_card_with_no_model_text():
    js = frontend_text("onboarding.js")
    for gone in ("ONBOARDING_SLIDES", "loadOnboardingDiagnostics", "renderOnboardingActions", "onboardingBack", "Pull a model"):
        assert gone not in js
    assert "files them by their words" in js and "Your notes live at" in js and "/storage" in js
    html = (ROOT / "frontend/index.html").read_text(encoding="utf-8")
    assert "onboarding-dots" not in html and "onboarding-back" not in html


def test_the_name_is_asked_once_and_saved_on_the_primary_press():
    js = frontend_text("onboarding.js")
    # A visible label since 2026-12-22 (it was the placeholder, gone once typing starts).
    assert 'label.textContent = "Your name (optional)"' in js and 'label.htmlFor = "onboarding-name"' in js and 'display_name: name' in js
    assert js.index("await saveOnboardingName();") < js.index("closeOnboarding();", js.index("async function onboardingNext"))
    #: The checklist's row says "Add your name" beside its field, so nothing is typed in the field to clip (2026-12-22).
    assert "input.placeholder" not in frontend_text("first-run.js")


def test_the_tour_is_offered_not_started():
    js = frontend_text("onboarding.js")
    body = js.split("async function onboardingNext() {", 1)[1].split("\n  }\n", 1)[0]
    assert "offerTour()" in body and "openTour" not in body
    assert "rememberWelcomed();" in js.split("function closeOnboarding() {", 1)[1].split("\n}\n", 1)[0]
    assert 'prefs.set("tourDone", "1")' in js.split("function rememberWelcomed() {", 1)[1].split("\n  }\n", 1)[0]
