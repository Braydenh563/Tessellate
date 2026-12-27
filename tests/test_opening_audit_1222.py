"""Source text: focus, a native dialog's Escape and a short window need a real
browser; each was measured in the running app (2026-12-22, the audit of the
opening), and this holds the line that made it right.
"""
from __future__ import annotations

from tests._app_js import frontend_text
from tests._css_paths import CSS_DIR

WIRING = "settings-wiring.js"


def _html() -> str:
    return frontend_text("index.html")


def test_a_dialog_over_an_overlay_keeps_its_own_escape():
    keys = frontend_text(WIRING)
    guard = keys.index('if (e.key === "Escape" && document.querySelector("dialog:modal")) return;')
    assert guard < keys.index("    closeOnboarding();"), "the recovery key's Escape also ended the welcome"


def test_escape_closes_the_password_prompt_from_any_of_its_controls():
    keys = frontend_text(WIRING)
    field = keys[keys.index('$("lock-password").addEventListener("keydown"') :].split("});", 1)[0]
    card = keys[keys.index('$("lock-overlay").addEventListener("keydown"') :].split("});", 1)[0]
    assert "Escape" not in field and "settleLockPrompt(false)" in card


def test_the_name_step_hands_the_focus_to_the_next_step():
    js = frontend_text("first-run.js")
    after = js.split("await renderFirstSteps(host);", 1)[1]
    #: Only a focus nobody else holds is taken (a quick note opened during the save keeps the keyboard).
    handed = after[after.index('(host.querySelector("button.start-step:not(.is-done)")') :]
    assert "host.contains(document.activeElement)) return" in after[: -len(handed)]


def test_the_tour_card_holds_the_focus_while_next_is_disabled():
    busy = frontend_text("tour.js").split("function tourBusy(", 1)[1].split("async function tourShow", 1)[0]
    assert busy.index("card.focus(") < busy.index('setBusy(next, true')


def test_the_tour_promises_no_time():
    assert "Two minutes" not in frontend_text("first-run.js")


def test_the_forgot_card_is_a_dialog_so_tab_stays_in_it():
    tag = _html().split('id="lock-forgot-card"', 1)[1].split(">", 1)[0]
    assert 'role="dialog"' in tag and 'aria-modal="true"' in tag
    #: A popup chooses a kind with the tab strip (its chosen pill also read 4.32:1 in dark).
    assert 'class="tabs-line popup-kinds lock-forgot-kinds" id="lock-forgot-kinds" role="tablist"' in _html()


def test_the_key_shown_once_has_no_window_controls():
    tag = _html().split('id="recovery-key-dialog"', 1)[1].split(">", 1)[0]
    assert "data-panel-fixed" in tag


def test_the_welcome_never_outgrows_its_own_cap():
    css = (CSS_DIR / "first-run-lazy.css").read_text(encoding="utf-8")
    assert "min-block-size: min(30rem, 88dvh)" in css
    assert ".onboarding-atlas {\n    display: none;" in css.split("@media (max-height: 599.98px)", 1)[1]


# --- the blind test of a first start, 2026-12-22 ----------------------------------------


def _onboarding() -> str:
    return frontend_text("onboarding.js")


def test_a_name_given_on_the_welcome_is_in_the_greeting_at_once():
    save = _onboarding().split("async function saveOnboardingName()", 1)[1].split("function renderOnboardingSlide", 1)[0]
    assert "renderDashboardGreeting()" in save


def test_no_shortcut_works_behind_the_welcome():
    keys = frontend_text(WIRING)
    held = keys.split("function notebookLocked()", 1)[1].split("\n}\n", 1)[0]
    assert '"lock-overlay"' in held and '"onboarding-overlay"' in held


def test_the_welcome_opens_on_its_name_field_except_by_touch():
    show = _onboarding().split("async function showOnboarding()", 1)[1].split("function closeOnboarding", 1)[0]
    assert "onboardingRun.name" in show and "(pointer: coarse)" in show


def test_the_recovery_offer_outlives_a_reload():
    #: The password the setup typed is gone after one, so the button asks for it.
    assert "offerRecoveryKey.ask()" in _onboarding() and "recovery_key_created_at" in _onboarding()


def test_about_names_the_data_folder_but_never_copies_it():
    about = frontend_text("settings-controls-about.js")
    assert "storage?.data_dir" in about and 'let folder = "";' in about
    #: Copy details goes into bug reports: the facts it copies hold no path.
    facts = about.split("function aboutFacts(health)", 1)[1].split("function aboutMotionText", 1)[0]
    assert "folder}" not in facts and "data_dir}" not in facts


def test_the_guide_sends_where_are_my_notes_to_about():
    from tessellate.ai import help_topics_core, help_topics_more_gaps

    said = "".join(__import__("pathlib").Path(m.__file__).read_text(encoding="utf-8") for m in (help_topics_core, help_topics_more_gaps))
    assert "Import & export shows where" not in said and "Settings, About names the folder" in said


def test_the_privacy_line_claims_no_reader_that_may_not_be_there():
    from pathlib import Path

    source = Path("src/tessellate/api/routes_privacy.py").read_text(encoding="utf-8")
    assert "Your notes are read by a model on this computer." not in source


def test_the_lock_wait_counts_in_seconds():
    assert "in ${left} s`" in frontend_text(WIRING)
