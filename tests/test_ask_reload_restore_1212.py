"""After a reload, Ask shows the answer this tab last asked (L-chat-554).

Source text: "Ask: a reload loses the answer on screen (it is kept in history).
Fix: reload shows the last Ask answer again."
"""

from __future__ import annotations

from tests._app_js import frontend_text


def test_the_question_is_kept_for_the_tab():
    assert "askReloadAnswer(question)" in frontend_text("js/ask-compose.js")
    assert 'sessionStorage.setItem("ask-open-question", asked)' in frontend_text("js/navigation-tabs.js")


def test_showing_ask_restores_from_history_without_asking_again():
    js = frontend_text("js/navigation-tabs.js")
    assert 'if (name === "ask") askReloadAnswer();' in js
    body = js[js.index("async function askReloadAnswer") :][:1100]
    assert "/ask-history?" in body and "viewAskHistoryTurn(turn.id)" in body
    assert "askQuestion" not in body
