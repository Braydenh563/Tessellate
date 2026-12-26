"""L-chat-953: a reply the token cap stops ends at its last full sentence, not mid-word.

Fake transport (CLAUDE.md section 4); the cap is reported by the server: `finish_reason: "length"` on the
OpenAI dialect, `done_reason: "length"` on Ollama's.
"""

from __future__ import annotations

import json

from tessellate.ai.answer_trim import to_last_sentence
from tessellate.ai.ollama_client import OllamaClient
from tessellate.ai.openai_client import OpenAICompatClient
from tests.test_chat_degrades import _Failing
from tests.test_composer_route_688 import _ask
from tests.test_engine_identity import _seed

WHOLE = "Ship Harbor to the public on the 14th of next month."


def test_the_last_full_sentence_or_list_line():
    assert to_last_sentence("Sam owes you $40. Priya owes you $25 for din") == "Sam owes you $40."
    assert to_last_sentence("- Sam: $40\n- Priya: $2") == "- Sam: $40"
    assert to_last_sentence('He said "go." Then we wen') == 'He said "go."'
    assert to_last_sentence("It costs $1.50 and the tot") == "It costs $1.50 and the tot"


class _Response:
    status_code = 200

    def __init__(self, frames):
        self.frames = frames

    def iter_lines(self):
        return [f"data: {json.dumps(f)}".encode() for f in self.frames] + [b"data: [DONE]"]

    def raise_for_status(self):
        return None

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def close(self):
        return None


def _frames(finish):
    return [{"choices": [{"delta": {"content": "Hi there"}, "finish_reason": None}]},
            {"choices": [{"delta": {}, "finish_reason": finish}]}, {"choices": [], "usage": {"completion_tokens": 2}}]


def test_the_openai_dialect_says_when_the_cap_stopped_it(app_state, monkeypatch):
    client = OpenAICompatClient(base_url="http://127.0.0.1:9/v1")
    for finish, cut in (("length", True), ("stop", False)):
        monkeypatch.setattr(client, "_post", lambda payload, stream, f=finish: _Response(_frames(f)))
        stats = [p for p in client.chat_stream("m", [{"role": "user", "content": "hi"}]) if "stats" in p][0]["stats"]
        assert bool(stats.get("cut_at_cap")) is cut


def test_ollama_says_when_the_cap_stopped_it(app_state):
    client = OllamaClient()
    assert client._stats_from({"done_reason": "length"}, "m").get("cut_at_cap") is True  # noqa: SLF001
    assert "cut_at_cap" not in client._stats_from({"done_reason": "stop"}, "m")  # noqa: SLF001


def test_the_bubble_ends_at_the_last_full_sentence(ai_client, fake_ollama, session, monkeypatch):
    _seed(session)
    from tessellate.core import deps

    def capped(_messages):
        yield {"content_delta": WHOLE + " The team will then"}
        yield {"stats": {"model": "m", "output_tokens": 20, "cut_at_cap": True}}

    monkeypatch.setattr(deps, "get_ollama", lambda: _Failing(fake_ollama, capped))
    out = _ask(ai_client, "What is the Harbor launch plan?", notes_only=True, use_tools=False, answer_from="ai")
    assert out["answer_final"][-1]["text"] == WHOLE, out


def test_a_weekday_beside_a_whole_date_is_the_dates_own():
    from tessellate.ai.answer_trim import fix_weekdays

    assert fix_weekdays("Your exam is on Monday, 14 March 2027, at 09:00.") == "Your exam is on Sunday, 14 March 2027, at 09:00."
    assert fix_weekdays("due Monday, March 14th, 2027") == "due Sunday, March 14th, 2027"
    assert fix_weekdays("on sunday 14 march 2027") == "on sunday 14 march 2027"
    assert fix_weekdays("Monday 31 February 2027 and Monday, 14 March") == "Monday 31 February 2027 and Monday, 14 March"
