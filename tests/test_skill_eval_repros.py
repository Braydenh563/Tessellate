"""The owner's `pytest -m evals` run against a 3B with an 8k window
(2026-11-29), each failure reproduced through a fake transport.

The real-model evals live in `tests/test_skill_evals.py` and
`tests/test_skills_evals.py`; these say what the app sent, which is what the
fixes changed. Whether a real 3B then succeeds is still the evals' question
(CLAUDE.md section 4).
"""

from __future__ import annotations

import json

import pytest

from tests.test_skill_evals import FIXTURE, _client


def _stream(client, skill: str, inputs: dict | None = None) -> list[dict]:
    body = {"question": skill, "skill": skill, "skill_inputs": inputs or {}}
    with client.stream("POST", "/chat/stream", json=body) as response:
        assert response.status_code == 200, response.read()
        return [json.loads(line) for line in response.iter_lines() if line]


@pytest.fixture()
def small_fake(app_state, fake_embeddings):
    """A fake model under small-model mode that records the tools each round
    was offered, beside the messages `FakeOllama` already records."""
    from tessellate.core import deps
    from tests.fakes import FakeOllama

    fake = FakeOllama(running=True)
    fake.offered = []
    play = fake.chat_tools

    def chat_tools(model, messages, tools, mode=None):
        fake.offered.append([t["function"]["name"] for t in tools])
        return play(model, messages, tools, mode)

    fake.chat_tools = chat_tools
    fake.librarian_reply = "Done."
    deps.override_ai(ollama=fake)
    deps.get_config().set_preference("small_model_mode", "on")
    return fake


def test_a_step_names_its_input_not_the_placeholder(small_fake):
    """Logged: "Check whether I already have notes on {{concept}}"."""
    small_fake.calls(("search_notes", {"query": "photosynthesis"}))
    client, _ids = _client([{"id": 1, "content": "Plants turn light into sugar."}])
    events = _stream(client, "Explain a concept", {"concept": "photosynthesis"})
    plan = next(e for e in events if e.get("type") == "plan")
    shown = [*plan["steps"], *(s["text"] for s in plan["step_specs"]), *(e["text"] for e in events if e.get("type") == "step")]
    assert not [text for text in shown if "{{" in text]
    assert "notes on photosynthesis" in plan["steps"][0]
    # The prompt was already filled; this keeps it so.
    sent = [str(m.get("content")) for messages in small_fake.tool_rounds for m in messages]
    assert sent and not [text for text in sent if "{{concept}}" in text]


def _rounds_of_step(fake, index: int) -> list[int]:
    """The recorded model rounds that belong to step `index` (0-based): the
    newest step instruction in a round's messages names its step."""
    rounds = []
    for n, messages in enumerate(fake.tool_rounds):
        marks = [str(m.get("content")) for m in messages if "This is step " in str(m.get("content"))]
        if marks and f"This is step {index + 1} of" in marks[-1]:
            rounds.append(n)
    return rounds


def test_the_loose_ends_write_up_is_offered_no_tool(small_fake):
    """Logged: step 3, "List each loose end with its note id, newest first",
    was offered four tools and told to use them, called search_notes and
    get_note 70, 69 and 68, and ran out of rounds, so all eight were missed."""
    client, ids = _client(FIXTURE["notes"])
    events = _stream(client, "Find loose ends")
    rounds = _rounds_of_step(small_fake, 2)
    assert rounds and all(small_fake.offered[n] == [] for n in rounds), small_fake.offered
    instruction = [str(m.get("content")) for m in small_fake.tool_rounds[rounds[0]] if "This is step 3 of" in str(m.get("content"))][-1]
    assert "Tools for this step" not in instruction
    final = [e for e in events if e.get("type") == "step" and e.get("index") == 2]
    assert final[-1]["state"] == "done", final


def test_an_offer_to_save_writes_nothing_even_when_the_model_calls_create_note(small_fake):
    """Logged: "Offer to save the explanation as a note" called create_note and
    the run came back {'unchanged': False}. An offer must not write."""
    from tessellate.core import deps
    from tessellate.core.database import Entry

    note = {"content": "Photosynthesis is how plants make their own food from light."}
    small_fake.calls(("search_notes", {"query": "photosynthesis"}), ("create_note", note), ("create_note", note))
    client, _ids = _client([{"id": 1, "content": "Plants turn light into sugar."}])
    with deps.get_db().session() as session:
        before = session.query(Entry).count()
    events = _stream(client, "Explain a concept", {"concept": "photosynthesis"})
    assert not [e for e in events if e.get("type") == "tool" and e.get("tool") == "create_note" and e.get("ok")]
    with deps.get_db().session() as session:
        assert session.query(Entry).count() == before
    offer = len(next(e for e in events if e.get("type") == "plan")["steps"]) - 1
    rounds = _rounds_of_step(small_fake, offer)
    assert rounds and all(small_fake.offered[n] == [] for n in rounds), small_fake.offered


def test_a_write_up_step_keeps_only_ask_user():
    """Asking the person writes nothing, so an interview's write-up keeps it;
    outside small-model mode a step is offered the skill's list as before."""
    from tessellate.ai.skill_runner import _step_tools

    spec = {"expects": "answer_only", "tools": []}
    assert _step_tools(spec, ["search_notes", "ask_user", "create_note"], True) == ["ask_user"]
    assert _step_tools(spec, ["search_notes", "create_note"], True) == []
    assert _step_tools(spec, ["search_notes", "create_note"], False) == ["search_notes", "create_note"]
    named = {"expects": "answer_only", "tools": ["create_note"]}
    assert _step_tools(named, ["search_notes", "create_note"], True) == ["create_note"]


def test_the_interview_write_up_can_still_save_once_asked():
    from tessellate.ai import skills

    interview = next(s for s in skills.BUILTIN_SKILLS if s["name"] == "Interview me about an idea")
    assert interview["steps"][-1]["tools"] == ["create_note"]
    from tessellate.ai.skill_runner import _step_tools

    assert _step_tools(interview["steps"][-1], interview["tools"], True) == ["create_note", "ask_user"]


def test_the_loose_ends_write_up_sees_every_candidate(small_fake):
    """Logged: step 3's state line read "notes #70, #69, #68 ... #40", the
    first page `list_notes` returned, not the candidates, and each earlier
    step's answer was cut at 600 characters, so step 3 saw about four of the
    eight in step 2's reads, and went to fetch the rest."""
    client, ids = _client(FIXTURE["notes"])
    _stream(client, "Find loose ends")
    rounds = _rounds_of_step(small_fake, 2)
    instruction = [str(m.get("content")) for m in small_fake.tool_rounds[rounds[0]] if "This is step 3 of" in str(m.get("content"))][-1]
    state = next(line for line in instruction.split("\n\n") if line.startswith("State so far"))
    planted = [ids[n["id"]] for n in FIXTURE["notes"] if n["loose_end"]]
    assert all(f"#{note_id}," in state or f"#{note_id};" in state for note_id in planted), state
    # The reads are the latest answer, which `librarian.history_messages`
    # keeps nearly whole; each candidate has its share of it.
    reads = [str(m.get("content")) for m in small_fake.tool_rounds[rounds[0]] if m.get("role") == "assistant"][-1]
    assert [f"#{note_id}:" in reads for note_id in planted] == [True] * 8, reads
    assert len(reads) <= 2400
