"""A card confirmed while the chat was empty never sends a turn without a question.

The owner, 2026-12-06: after "Start a meeting" was confirmed in the popup Agent,
every message in Chat ("hello", "test", "hewwow") came back "The question is
missing.". `chatHistoryToSend` spread the last turn of an empty history
(`{ ...undefined, done_act }`), the server refused the request (422, ChatTurn
needs its question), and it went on refusing until a reload.
"""

import json
import re
import shutil
import subprocess

import pytest

from tests._app_js import frontend_text

pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="needs node")


def _history(turns: list[dict], ran: dict | None) -> list[dict]:
    source = frontend_text("answer-kit.js")
    body = re.search(r"^(\s*)function chatHistoryToSend\(\) \{\n.*?\n\1\}\n", source, re.S | re.M).group(0)
    script = f"""
const $ = () => ({{ querySelectorAll: () => [] }});
const chatConv = {{ turns: {json.dumps(turns)} }};
const chatSummary = null, MAX_CLIENT_HISTORY = 20;
{body}
chatHistoryToSend.ran = {json.dumps(ran)};
process.stdout.write(JSON.stringify(chatHistoryToSend()));
"""
    return json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout)


def test_a_card_confirmed_in_an_empty_chat_adds_no_turn():
    assert _history([], {"label": "start meeting", "turns": 0}) == []


def test_a_card_confirmed_on_the_last_turn_still_names_what_ran():
    sent = _history([{"question": "start a meeting", "answer": "Done."}], {"label": "start meeting", "turns": 1})
    assert sent == [{"question": "start a meeting", "answer": "Done.", "done_act": "start meeting"}]


def test_every_turn_sent_has_a_question():
    for turns, ran in (([], {"label": "x", "turns": 0}), ([{"question": "q", "answer": "a"}], {"label": "x", "turns": 1})):
        assert all("question" in t for t in _history(turns, ran))
