""" "Open note 9999. If it is not there, tell me what the plumber note says": the app runs the second half's search itself.

A real 1.5B failed this in ten runs of ten: the first read failed and it wrote an apology instead of a second call.
"""

from __future__ import annotations

import json

import pytest

from tessellate.ai import agent, toolwords
from tessellate.core import deps
from tessellate.entry import manager
from tests.test_agent_small_model import _Models, _Recorder

ASKED = "Open note 9999. If it is not there, tell me what the plumber note says"


@pytest.mark.parametrize(("asked", "rest"), [
    (ASKED, "tell me what the plumber note says"),
    ("open note 9999, if it doesn't exist show me the rent one", "show me the rent one"),
    ("Read note 41. If there is no such note, find the gym plan.", "find the gym plan"),
    ("get note 7, otherwise tell me about the boiler", "tell me about the boiler"),
    ("open note 9999", ""),
    ("open note 12 and tell me if it is not finished", ""),
    ("open note 12. If it is there, delete it", ""),
    ("what does note 5 say about the plumber, he is not there otherwise", ""),
])
def test_the_second_half_is_read(asked, rest):
    assert toolwords.or_else(asked) == rest


class _Reader(_Recorder):
    """The recorder, keeping the messages of its last round."""

    def chat_tools_stream(self, model, messages, offered, mode=None):
        self.sent = [dict(m) for m in messages]
        yield from super().chat_tools_stream(model, messages, offered, mode)


def _run(asked: str, call: dict) -> tuple[list[dict], list[dict]]:
    recorder = _Reader(rounds=[[call]], content="He is coming on Tuesday.")
    with deps.get_db().session() as session:
        for text in ("Plumber: coming on Tuesday at 9", "Gym plan: legs on Monday"):
            manager.create_entry(session, text, "Misc", [])
        events = list(agent.run_agent(session, asked, [], _Models("qwen2.5:1.5b"), recorder))
    return events, recorder.sent


def test_a_missing_note_brings_the_notes_the_second_half_asks_for(app_state, fake_embeddings):
    events, _ = _run(ASKED, {"name": "get_note", "arguments": {"note_id": 9999}})
    steps = [(e["tool"], e["ok"]) for e in events if e["type"] == "tool"]
    assert steps == [("get_note", False), ("search_notes", True)]


def test_the_model_is_handed_them_with_the_failure(app_state, fake_embeddings):
    _, sent = _run(ASKED, {"name": "get_note", "arguments": {"note_id": 9999}})
    told = [m["content"] for m in sent if m.get("role") == "tool"]
    assert len(told) == 1 and "coming on Tuesday at 9" in told[0] and "No note with id 9999" in told[0]
    assert "search_notes" not in json.dumps(told[0])


def test_a_miss_with_no_second_half_is_only_a_miss(app_state, fake_embeddings):
    events, _ = _run("Open note 9999", {"name": "get_note", "arguments": {"note_id": 9999}})
    assert [e["tool"] for e in events if e["type"] == "tool"] == ["get_note"]
