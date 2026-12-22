"""After a reload, Ask shows the answer this tab last asked (L-chat-554).

Source text: "Ask: a reload loses the answer on screen (it is kept in history).
Fix: reload shows the last Ask answer again."
"""

from __future__ import annotations

from tests._app_js import frontend_text


def test_the_question_is_kept_for_the_tab():
    assert "askReloadAnswer(question)" in frontend_text("js/ask-compose.js")
    assert 'sessionStorage.setItem("ask-open-question", JSON.stringify({ q: asked, at: Date.now() }))' in frontend_text("js/capture-ask-late.js")


def test_showing_ask_restores_from_history_without_asking_again():
    assert 'if (name === "ask") askReloadAnswer();' in frontend_text("js/navigation-tabs.js")
    js = frontend_text("js/capture-ask-late.js")
    body = js[js.index("async function askReloadAnswer") :][:1700]
    assert "/ask-history?" in body and "viewAskHistoryTurn(turn.id)" in body
    assert "askQuestion" not in body


def _reopened(turns: list[dict], asked_at: int, now: int) -> list:
    """Run `askReloadAnswer` in node with the page's pieces stubbed; the turn ids it reopened."""
    import json
    import shutil
    import subprocess

    js = frontend_text("js/capture-ask-late.js")
    start = js.index("async function askReloadAnswer")
    fn = js[start : js.index("\n}\n", start) + 3]
    script = f"""
const store = {{ "ask-open-question": JSON.stringify({{ q: "gym", at: {asked_at} }}) }};
global.sessionStorage = {{ getItem: (k) => store[k] ?? null, setItem: (k, v) => {{ store[k] = v; }} }};
const opened = [];
const $ = () => ({{ textContent: "" }});
const apiJson = async () => ({{ turns: {json.dumps(turns)} }});
const ensureModule = async () => true;
const viewAskHistoryTurn = (id) => opened.push(id);
const parseServerTime = (iso) => new Date(iso);
{fn}
askReloadAnswer().then(() => console.log(JSON.stringify(opened)));
"""
    node = shutil.which("node")
    assert node, "node is needed for the frontend checks"
    out = subprocess.run([node, "-e", script], capture_output=True, text=True, timeout=30, check=True).stdout
    return json.loads(out)


def test_an_older_turn_with_the_same_words_is_not_brought_back_under_a_fresh_answer():
    """L-chat-694: a quiz reply is never saved, so "gym" found the "gym" asked 13h ago and the head said "asked 13h ago"."""
    asked = 1_766_000_000_000  # 2025-12-17T19:33:20Z, a fixed instant
    old = {"id": 7, "question": "gym", "created_at": "2025-12-17T06:33:20+00:00"}
    assert _reopened([old], asked, asked) == []
    fresh = {"id": 9, "question": "gym", "created_at": "2025-12-17T19:33:25+00:00"}
    assert _reopened([fresh, old], asked, asked) == [9]
