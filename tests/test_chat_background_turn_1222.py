"""Source text: the last test only, its guards sit in lazy stream stages that need a whole live turn to run.

An answer still being written for one chat writes nothing into the chat on screen (chat hunt, 2026-12-22).

Leave a chat mid-answer and "The model is writing…" stood under the new, empty one for good. The same turn could also
fill its box, open its summary review, or take the next typed words as an answer to its own question; and a "yes" in
the next chat went to the offer the chat before it had made.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess

import pytest

from tests._app_js import JS_DIR, app_js_text


def _js(name: str) -> str:
    return (JS_DIR / name).read_text(encoding="utf-8")


def _node(script: str) -> dict:
    return json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout)


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_the_status_line_is_written_only_by_the_chat_on_screen():
    """Runs the page's own code in node with stubs: no browser runs in this suite."""
    own = re.search(r"ownStatus: (\(status, viewing\) => \(\{.*?^    \}\)),", _js("chat-turn.js"), re.S | re.M).group(1)
    got = _node(
        f"""const own = {own};
let here = true; const line = {{ textContent: "", classList: {{}} }}; const mine = own(line, () => here);
mine.textContent = "writing"; const seen = [line.textContent, mine.textContent];
here = false; line.textContent = ""; mine.textContent = "writing";
console.log(JSON.stringify({{ seen, after: line.textContent }}));"""
    )
    assert got == {"seen": ["writing", "writing"], "after": ""}
    assert "t.status = chatSendTurn.stage.ownStatus(status, viewing);" in _js("chat-turn.js")


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_leaving_a_chat_takes_its_error_and_its_offer_with_it():
    """Runs the page's own code in node with stubs: no browser runs in this suite."""
    release = re.search(r"^function releaseChatComposer\(.*?^\}", _js("chat-attach.js"), re.S | re.M).group(0)
    got = _node(
        f"""var chatController = null, chatStreaming = null, attachedDocuments = [], chatWeb = {{ lastUrl: "x" }}, chatQueue = {{ leave() {{}} }};
const status = {{ textContent: "HTTP 500", red: true, classList: {{ remove() {{ status.red = false; }} }} }};
const $ = () => status;
function chatHistoryToSend() {{}}
Object.assign(chatHistoryToSend, {{ heldOffer: "o1", ran: {{ label: "made" }} }});
globalThis.window = globalThis; window.chatHistoryToSend = chatHistoryToSend;
{release}
releaseChatComposer();
console.log(JSON.stringify({{ said: status.textContent, red: status.red, offer: chatHistoryToSend.heldOffer, ran: chatHistoryToSend.ran }}));"""
    )
    assert got == {"said": "", "red": False, "offer": "", "ran": None}


def test_a_turn_out_of_view_leaves_the_composer_and_the_review_alone():
    """Read from source: the wiring between files, which only a browser would run end to end."""
    js = app_js_text()
    for guarded in (
        "if (t.viewing()) renderChatContextMeter(event);",
        "chatAwaitingAgentAnswer = viewing() || chatAwaitingAgentAnswer;",
        "if (viewing()) showCompressReview(event, event.turns);",
        "if (t.viewing()) chatWeb.lastUrl = turnSources.find(",
        "if (viewing()) chatHistoryToSend.heldOffer = ",
        "if (viewing() && input && !input.value.trim())",
    ):
        assert guarded in js
