"""How an Ask question that did not finish leaves the screen (chat hunt, 2026-12-22).

Stopped or failed before the notes arrived, the records column said "Searching your notes…" for good and a first
question had no Regenerate; New chat pressed mid-answer let the old answer finish into the new talk.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess

import pytest

from tests._app_js import JS_DIR


def _run(body: str) -> list:
    ended = re.search(r"^  askQuestion\.ended = .*?^  \};", (JS_DIR / "ask-browser.js").read_text(encoding="utf-8"), re.S | re.M)
    assert ended, "nothing tidies a question that did not finish"
    script = f"""const log = [], el = (id) => ({{ replaceChildren: () => log.push(`empty ${{id}}`), classList: {{ add: () => log.push(`hide ${{id}}`), toggle: (name, on) => log.push(`error ${{on}}`) }}, set textContent(text) {{ log.push(text); }} }});
let searching = true, conversation = [];
const $ = el, show = (...ids) => log.push(ids.join("+")), renderMarkdown = (box, text) => log.push(`draw ${{text}}`), askQuestion = {{}};
const setTimeout = () => {{}}, document = {{ querySelector: (css) => (css.includes(".ask-searching") ? searching : el("records")) }};
const turn = (answerRaw, talk = conversation) => ({{ talk, answerBox: el("answer"), answerRaw, renderLive: {{ stop: () => log.push("stop paint") }} }});
{ended.group(0)}
const stop = Object.assign(new Error("x"), {{ name: "AbortError" }});
{body}
console.log(JSON.stringify(log));"""
    return json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout)


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_a_failed_first_question_stops_searching_and_can_be_asked_again():
    """Runs the page's own code in node with stubs: no browser runs in this suite."""
    log = _run('log.push(askQuestion.ended(new Error("The model fell over."), turn("")));')
    assert log == ["stop paint", "draw ", "empty raw-results", "hide records", "The model fell over.", "error true", "retry-btn+new-chat-btn", False]


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_stop_keeps_what_was_written_and_the_notes_that_came():
    """Runs the page's own code in node with stubs: no browser runs in this suite."""
    log = _run('searching = null; log.push(askQuestion.ended(stop, turn("Half an ans")));')
    assert log == ["stop paint", "draw Half an ans", "Stopped.", "error false", "retry-btn+new-chat-btn", "copy-btn+speak-btn", True]


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_new_chat_ends_the_answer_and_keeps_nothing_of_it():
    """Runs the page's own code in node with stubs: no browser runs in this suite."""
    assert _run('log.push(askQuestion.ended(stop, turn("Half", [])));') == ["stop paint", "empty answer", True]
    more = (JS_DIR / "capture-ask-more.js").read_text(encoding="utf-8")
    new_chat = re.search(r"^function newChat\(\) \{.*?^\}", more, re.S | re.M).group(0)
    assert new_chat.index("stopAnswer()") < new_chat.index("conversation = []")
    asking = (JS_DIR / "ask-compose.js").read_text(encoding="utf-8")
    assert "askQuestion.ended(error, { talk, answerBox, answerRaw, renderLive })" in asking and "const talk = conversation;" in asking
