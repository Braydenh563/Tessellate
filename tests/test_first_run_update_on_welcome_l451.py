"""Source text: the first-run queue (welcome, recovery key, updates).

L451 put the update question on the welcome's preferences card; L-chat-956 (one welcome card) took it off, so the
update dialog (update-dialogs.js) asks it after the welcome closes, once, and skips an answered question.
"""

from __future__ import annotations

from tests._app_js import frontend_text


def test_the_welcome_no_longer_carries_the_update_choice():
    js = frontend_text("onboarding.js")
    assert "onboarding-pref-update" not in js and '"/update/choice"' not in js and "saveUpdateChoice" not in js


def test_the_dialog_still_skips_an_answered_question():
    assert "prefsCache?.update_choice_made !== false ? Promise.resolve(undefined)" in frontend_text("update-dialogs.js")
