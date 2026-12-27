"""L-chat-634: with a model on, the records engine is a tool (`read_records`), so the model gets the rows and
the page draws the same layout as with no model; the facts match model off (CHAT_PLAN decision 75).

The owner, 2026-12-13: "can it also do multiple things like if I ask what are my notebook statistics and can
you show me the last 12 notes I wrote?? and it can do that and even show it to me in a cool ui layout. the ai
should be able to do the same and better in the same cool ui layouts". Fake transport only (CLAUDE.md
section 4); the real-model case is `tests/evals/test_records_tool_eval.py`.
"""

from __future__ import annotations

import importlib
import json

import pytest

from tessellate.ai import tools
from tessellate.ai.tools._common import ToolError
from tessellate.ai.tools.tool_records import MAX_ROWS, _read_records
from tests import _seed_composer_1212 as base
from tests._clock import pin_clock
from tests.test_chat_quiz_route_l283 import _chat

# Loading the chat route hands the tool its reader, as the app does.
importlib.import_module("tessellate.api.chat_extra")

NEWEST = "the last 12 notes I wrote"


@pytest.fixture
def seeded(session, monkeypatch):
    pin_clock(monkeypatch, base.NOW)
    base.seed(session)
    base.seed_reminders(session)
    return session


def _layouts(said: dict) -> list[dict]:
    return [e["layout"] for e in said.get("panel", []) if e.get("panel") == "layout"]


def _ids(layout: dict) -> list[int]:
    return [i["id"] for i in layout.get("items") or layout.get("rows") or [] if "id" in i]


def test_the_tool_is_offered_to_a_model(app_state):
    names = [t["function"]["name"] for t in tools.ollama_tools()]
    assert "read_records" in names


def test_the_tool_hands_the_model_the_rows_and_the_page_its_layout(seeded):
    out = _read_records(seeded, {"question": NEWEST})
    assert out["found"] and out["answer"].startswith("Your twelve newest notes")
    assert len(out["rows"]) == 12 and all(isinstance(r["id"], int) for r in out["rows"])
    assert out["layout"]["kind"] == "cards" and _ids(out["layout"]) == [r["id"] for r in out["rows"]]
    assert len(out["rows"]) <= MAX_ROWS


def test_counts_by_group_come_back_as_groups_and_a_table(seeded):
    out = _read_records(seeded, {"question": "my notes per category"})
    assert out["groups"][0] == {"key": "Health", "count": 6}
    assert out["layout"]["kind"] == "table" and out["layout"]["rows"][0]["count"] == 6


def test_a_question_that_is_not_a_records_query_says_so(seeded):
    out = _read_records(seeded, {"question": "what is the meaning of life"})
    assert out["found"] is False and "search_notes" in out["note_to_model"]
    with pytest.raises(ToolError):
        _read_records(seeded, {"question": "  "})


@pytest.fixture
def model_said(seeded, fake_ollama, fake_embeddings, ai_client):
    """A model turn where "the model" asks the records tool, then writes its answer."""
    fake_ollama.calls(("read_records", {"question": NEWEST}))
    said = _chat(ai_client, "what have I been writing lately?")
    return said, fake_ollama


def test_the_model_fills_the_same_layout_as_model_off(model_said, client):
    said, _ = model_said
    tool = [e for e in said.get("tool", []) if e["tool"] == "read_records"]
    assert tool and tool[0]["ok"], said.get("tool")
    with_model = _layouts(said)
    without = _layouts(_chat(client, "can you show me " + NEWEST))
    assert len(with_model) == 1 and len(without) == 1
    assert with_model[0]["kind"] == without[0]["kind"] == "cards"
    assert _ids(with_model[0]) == _ids(without[0]) and len(_ids(without[0])) == 12


def test_the_model_reads_the_rows_once_not_the_layout(model_said):
    _, fake = model_said
    read = [m["content"] for round_ in fake.tool_rounds for m in round_ if m.get("role") == "tool" and m.get("tool_name") == "read_records"]
    assert read, "the model was never handed the tool's result"
    payload = json.loads(read[-1])
    assert "layout" not in json.dumps(payload) and "1:1 with Dana" in json.dumps(payload)


@pytest.fixture(params=["model", "none"])
def ask(request, seeded):
    if request.param == "model":
        request.getfixturevalue("fake_ollama")
        request.getfixturevalue("fake_embeddings")
        client = request.getfixturevalue("ai_client")
    else:
        client = request.getfixturevalue("client")
    return lambda q: _chat(client, q)


def test_the_owners_two_asks_draw_the_same_rows_model_or_none(ask):
    said = ask("what are my notebook statistics and can you show me the last 12 notes I wrote")
    text = said["text"]
    assert text.index("**What are my notebook statistics?**") < text.index("**Can you show me the last 12 notes I wrote?**")
    cards = [layout for layout in _layouts(said) if layout["kind"] == "cards"]
    assert len(cards) == 1 and _ids(cards[0])[:3] == [32, 12, 17] and len(_ids(cards[0])) == 12
    assert "Your twelve newest notes" in text and len(said["done"]) == 1


def _listing(fake_ollama, ai_client, *calls):
    fake_ollama.calls(*calls)
    return _chat(ai_client, "what have I been writing lately?")


def test_a_model_that_lists_the_newest_notes_gets_the_same_cards(seeded, fake_ollama, fake_embeddings, ai_client, request):
    """L-chat-7741: `list_notes` answered in prose alone while `read_records` drew cards."""
    said = _listing(fake_ollama, ai_client, ("list_notes", {"limit": 12, "offset": 0}))
    without = _layouts(_chat(request.getfixturevalue("client"), "can you show me " + NEWEST))  # asked for after: it turns the model off
    assert [layout["kind"] for layout in _layouts(said)] == ["cards"]
    assert _ids(_layouts(said)[0]) == _ids(without[0])


def test_a_list_read_on_the_way_to_something_else_draws_no_cards(seeded, fake_ollama, fake_embeddings, ai_client):
    said = _listing(fake_ollama, ai_client, ("list_notes", {"limit": 12}), ("count_notes", {}))
    assert [e["tool"] for e in said["tool"]] == ["list_notes", "count_notes"]
    assert _layouts(said) == []


def test_a_later_page_of_the_walk_draws_no_cards(seeded, fake_ollama, fake_embeddings, ai_client):
    assert _layouts(_listing(fake_ollama, ai_client, ("list_notes", {"limit": 5, "offset": 5}))) == []
