"""L-chat-1544: a forced round that came back as prose is asked again under a call schema.

Qwen2.5-1.5B on llama-server does not hold `tool_choice: "required"` (1 of 3
direct requests, 1 of 5 web evals). The prose is held back, the round is
asked again with `response_format` json_schema and no tools (the server
refuses both together), and the JSON it returns is the call. Fake transport.
"""

from __future__ import annotations

import json

from tessellate.ai import forced_call
from tests.fakes_http import FakeResponse, sse

TOOLS = [
    {"type": "function", "function": {"name": "web_search", "description": "Search the web. Returns results.",
                                      "parameters": {"type": "object", "properties": {"query": {"type": "string"}},
                                                     "required": ["query"]}}},
    {"type": "function", "function": {"name": "read_url", "description": "Read a page",
                                      "parameters": {"type": "object", "properties": {"url": {"type": "string"}}}}},
]
MESSAGES = [{"role": "user", "content": "search the web for the population of Lisbon"}]
PROSE = FakeResponse(lines=sse({"choices": [{"delta": {"content": "Lisbon has about 550,000 people."}}]}))


def _run(client, tool_choice="required"):
    return list(client.chat_tools_stream("m", MESSAGES, TOOLS, tool_choice=tool_choice))


def _schema_answer(content):
    return FakeResponse(payload={"choices": [{"message": {"content": content}}]})


def test_prose_in_a_forced_round_is_asked_again_under_the_call_schema(app_state, openai_client, capture_post):
    call = json.dumps({"name": "web_search", "arguments": {"query": "population of Lisbon"}})
    capture_post.queue.extend([PROSE, _schema_answer(call)])
    events = _run(openai_client)
    second = capture_post.sent[1]["json"]
    assert "tools" not in second and "tool_choice" not in second, "the server refuses a schema beside tools"
    assert second["response_format"]["type"] == "json_schema"
    assert second["messages"][-1]["content"].startswith(forced_call.CALL_LINE)
    assert "web_search (Search the web)" in second["messages"][-1]["content"]
    final = events[-1]["final"]
    assert [c["name"] for c in final["tool_calls"]] == ["web_search"]
    assert final["tool_calls"][0]["arguments"] == {"query": "population of Lisbon"}
    assert not [e for e in events if "content_delta" in e], "the forced round's prose is never shown"
    assert final["content"] == "" and final["streamed"] is False


def test_a_refused_schema_keeps_the_prose_answer(app_state, openai_client, capture_post):
    capture_post.queue.extend([PROSE, FakeResponse(status=400, text="unsupported")])
    events = _run(openai_client)
    shown = "".join(e.get("content_delta", "") for e in events)
    assert shown == "Lisbon has about 550,000 people."
    assert events[-1]["final"]["tool_calls"] == [] and events[-1]["final"]["streamed"] is True


def _long(words=400):
    """A reply that never ends by itself: the frames a server goes on sending."""
    return FakeResponse(lines=sse(*({"choices": [{"delta": {"content": f"word{i} "}}]} for i in range(words))))


def test_a_forced_round_is_left_as_soon_as_it_is_plainly_prose(app_state, openai_client, capture_post, monkeypatch):
    """It was read to the reply cap: 2,048 tokens, 140 s on a small model, all thrown away."""
    read, frames = [], openai_client._sse_payloads
    monkeypatch.setattr(openai_client, "_sse_payloads", lambda response: (read.append(p) or p for p in frames(response)))
    capture_post.queue.extend([_long(), _schema_answer(json.dumps({"name": "read_url", "arguments": {"url": "https://example.com"}}))])
    events = _run(openai_client)
    assert len(read) < 40
    assert [c["name"] for c in events[-1]["final"]["tool_calls"]] == ["read_url"]
    assert not [e for e in events if "content_delta" in e]


def test_prose_that_was_left_early_is_never_shown_cut_short(app_state, openai_client, capture_post):
    capture_post.queue.extend([_long(), FakeResponse(status=400, text="unsupported"), PROSE])
    events = _run(openai_client)
    assert "".join(e.get("content_delta", "") for e in events) == "Lisbon has about 550,000 people."
    assert len([e for e in events if "final" in e]) == 1
    assert "tool_choice" not in capture_post.sent[2]["json"]


def test_an_unforced_round_is_never_asked_twice(app_state, openai_client, capture_post):
    capture_post.queue.append(PROSE)
    events = _run(openai_client, tool_choice=None)
    assert len(capture_post.sent) == 1
    assert "".join(e.get("content_delta", "") for e in events) == "Lisbon has about 550,000 people."


def test_a_forced_round_that_called_is_not_asked_again(app_state, openai_client, capture_post):
    capture_post.queue.append(FakeResponse(lines=sse({"choices": [{"delta": {"tool_calls": [
        {"index": 0, "id": "a", "function": {"name": "web_search", "arguments": '{"query": "Lisbon"}'}}]}}]})))
    events = _run(openai_client)
    assert len(capture_post.sent) == 1
    assert [c["name"] for c in events[-1]["final"]["tool_calls"]] == ["web_search"]


def test_the_schema_is_one_shape_per_tool_with_its_own_parameters():
    schema = forced_call.call_schema(TOOLS)
    assert [s["properties"]["name"] for s in schema["anyOf"]] == [{"const": "web_search"}, {"const": "read_url"}]
    assert schema["anyOf"][0]["properties"]["arguments"]["required"] == ["query"]


def _prose_stream(read: list, pieces: int, piece: str = "Here is all I know about Lisbon, at length. "):
    """A reply of `pieces` chunks that notes how many were read."""
    def lines():
        for n in range(pieces):
            read.append(n)
            yield sse({"choices": [{"delta": {"content": piece}}]})[0]
        yield "data: [DONE]"
    return lines()


def test_a_forced_round_s_prose_is_cut_short_not_waited_for(app_state, openai_client, capture_post):
    """2026-12-26, a real 1.5B told to tag two notes: 2,048 tokens of prose nobody saw, 235 s, then the schema ask. The
    agent's reply cap reads what is shown, and a forced round shows nothing."""
    read: list[int] = []
    call = json.dumps({"name": "web_search", "arguments": {"query": "Lisbon"}})
    capture_post.queue.extend([FakeResponse(lines=_prose_stream(read, 400)), _schema_answer(call)])
    events = _run(openai_client)
    assert len(read) < 12
    assert [c["name"] for c in events[-1]["final"]["tool_calls"]] == ["web_search"]
    assert not [e for e in events if "content_delta" in e]


def test_a_sentence_before_the_call_is_not_cut(app_state, openai_client, capture_post):
    frames = [{"choices": [{"delta": {"content": "I will search the web for the population of Lisbon now. "}}]},
              {"choices": [{"delta": {"tool_calls": [{"index": 0, "id": "a", "function": {"name": "web_search", "arguments": '{"query": "Lisbon"}'}}]}}]}]
    capture_post.queue.append(FakeResponse(lines=sse(*frames)))
    assert [c["name"] for c in _run(openai_client)[-1]["final"]["tool_calls"]] == ["web_search"]
    assert len(capture_post.sent) == 1


def test_a_server_without_schemas_still_gives_its_whole_answer(app_state, openai_client, capture_post):
    """The cut reply is not shown as the answer: the round is asked again unforced, and the next forced one is let run."""
    whole = "Lisbon has about 550,000 people. " * 12
    long = {"choices": [{"delta": {"content": whole}}]}
    capture_post.queue.extend([FakeResponse(lines=_prose_stream([], 40)), FakeResponse(status=400, text="unsupported"), FakeResponse(lines=sse(long))])
    events = _run(openai_client)
    assert "".join(e.get("content_delta", "") for e in events) == whole
    assert "tool_choice" not in capture_post.sent[2]["json"]
    read: list[int] = []
    capture_post.queue.extend([FakeResponse(lines=_prose_stream(read, 40)), FakeResponse(status=400, text="unsupported")])
    _run(openai_client)
    assert len(read) == 40
