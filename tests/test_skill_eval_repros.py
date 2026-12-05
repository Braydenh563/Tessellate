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


def _stream(client, skill: str, inputs: dict | None = None, only_step: int | None = None) -> list[dict]:
    body = {"question": skill, "skill": skill, "skill_inputs": inputs or {}, "skill_only_step": only_step}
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
        if tools:
            return play(model, messages, tools, mode)
        # A round offered no tool schema has nothing to call, whatever the
        # script holds: the scripted call waits for a round that offers tools.
        held, fake.tool_script = fake.tool_script, []
        try:
            return play(model, messages, tools, mode)
        finally:
            fake.tool_script = held

    fake.chat_tools = chat_tools
    fake.librarian_reply = "Done."
    deps.override_ai(ollama=fake)
    deps.get_config().set_preference("small_model_mode", "on")
    # The logged run's model, so the round cap is the one it ran under
    # (`SMALL_MODEL_MAX_ROUNDS`): an unsized name has none.
    deps.get_config().set_preference("chat_model", "granite4.1:3b")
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


def test_a_later_step_sees_an_earlier_steps_list_whole(small_fake):
    """Step 1's scan list reached step 3 cut to 600 characters
    (`librarian.MAX_HISTORY_ANSWER_CHARS`, a rule for old chat answers): the
    runner already bounds a step's answer, so a step's own history keeps it."""
    client, ids = _client(FIXTURE["notes"])
    events = _stream(client, "Find loose ends")
    rounds = _rounds_of_step(small_fake, 2)
    said = [str(m.get("content")) for m in small_fake.tool_rounds[rounds[0]] if m.get("role") == "assistant"]
    scan = next(e for e in events if e.get("type") == "step" and e.get("index") == 0 and e.get("state") == "done")
    assert len(said) >= 2 and len(said[-2]) > 600, [len(text) for text in said]
    planted = [ids[n["id"]] for n in FIXTURE["notes"] if n["loose_end"]]
    assert all(f"#{note_id}" in said[-2] for note_id in planted), said[-2]
    assert scan


def test_an_old_chat_answer_is_still_clipped():
    from tessellate.ai import librarian

    turns = [{"question": "q1", "answer": "a" * 2000}, {"question": "q2", "answer": "b" * 10}]
    assert len(librarian.history_messages(turns)[1]["content"]) == librarian.MAX_HISTORY_ANSWER_CHARS


def _three_notes():
    return _client(
        [
            {"id": 1, "content": "Dentist moved to Thursday at 3."},
            {"id": 2, "content": "Ideas for the garden: raised beds, a water butt."},
            {"id": 3, "content": "Finished the quarterly report draft."},
        ]
    )


def test_a_step_that_has_its_result_and_reaches_past_it_is_told_to_answer(small_fake):
    """A step whose tool has worked and whose next round only reaches for a
    tool it was not offered (here the next step's get_note) is asked for its
    answer with the tools withdrawn, rather than offered the same tool again
    until it runs out of rounds."""
    from tessellate.ai.agent_policy import SETTLE_NUDGE

    small_fake.calls(("list_notes", {}), ("get_note", {"note_id": 1}))
    client, _ids = _three_notes()
    events = _stream(client, "Summarise my week")
    rounds = _rounds_of_step(small_fake, 0)
    assert [small_fake.offered[n] for n in rounds] == [["list_notes"], ["list_notes"], []], small_fake.offered
    assert str(small_fake.tool_rounds[rounds[-1]][-1]["content"]) == SETTLE_NUDGE
    first = [e for e in events if e.get("type") == "step" and e.get("index") == 0]
    assert first[-1]["state"] == "done", first


def test_a_repeated_read_is_a_dead_end_too(small_fake):
    from tessellate.ai.agent_policy import SETTLE_NUDGE

    small_fake.calls(("list_notes", {}), ("list_notes", {}))
    client, _ids = _three_notes()
    _stream(client, "Summarise my week")
    rounds = _rounds_of_step(small_fake, 0)
    assert small_fake.offered[rounds[2]] == []
    assert str(small_fake.tool_rounds[rounds[2]][-1]["content"]) == SETTLE_NUDGE


def test_a_step_still_making_progress_keeps_its_tools(small_fake):
    """Paging is progress: each new page is a new call that worked."""
    small_fake.calls(("list_notes", {"offset": 0, "limit": 1}), ("list_notes", {"offset": 1, "limit": 1}))
    client, _ids = _three_notes()
    _stream(client, "Summarise my week")
    rounds = _rounds_of_step(small_fake, 0)
    assert all(small_fake.offered[n] == ["list_notes"] for n in rounds[:3]), small_fake.offered


def test_a_turn_outside_a_skill_never_settles(fake_ollama, app_state):
    """An ordinary chat turn is bounded by its own rounds; settling is a step's."""
    import inspect

    from tessellate.ai import agent

    assert inspect.signature(agent.run_agent).parameters["settle"].default is False


def _step_state(events: list[dict], index: int) -> str:
    return [e for e in events if e.get("type") == "step" and e.get("index") == index][-1]["state"]


def test_a_read_step_that_has_stopped_is_done_at_the_round_limit(small_fake):
    """Logged: Auto-tag my notes on "mixed", step 3 ("Read each of those notes
    with get_note"), ran out of rounds over three notes. One note a round is
    three rounds; then the model reached for tag_note, the next step's tool,
    until the rounds ran out, and the step was marked stalled as if cut off
    mid-job."""
    client, ids = _three_notes()
    a, b, c = ids[1], ids[2], ids[3]
    small_fake.calls(
        ("get_note", {"note_id": a}),
        ("get_note", {"note_id": b}),
        ("get_note", {"note_id": c}),
        # and a 3B keeps reaching for it until the rounds run out
        *[("tag_note", {"note_id": a, "tags": ["health"]})] * 4,
    )
    small_fake.librarian_reply = "Read all three: a dentist time, garden ideas and a work report."
    events = _stream(client, "Auto-tag my notes", only_step=2)
    assert any(e.get("type") == "limit" and e.get("stuck") for e in events)
    assert _step_state(events, 2) == "done"
    assert "Read all three" in "".join(e.get("delta", "") for e in events if e.get("type") == "answer")
    assert not [e for e in events if e.get("type") == "tool" and e.get("tool") == "tag_note" and e.get("ok")]


def test_a_pair_read_that_reaches_for_link_notes_answers(small_fake):
    """Logged: Link related notes on "dentist", step 2 ("Read both notes of a
    pair with get_note"), ran out of rounds: both reads, then link_notes,
    which that step is not offered."""
    client, ids = _three_notes()
    small_fake.calls(
        ("get_note", {"note_id": ids[1]}),
        ("get_note", {"note_id": ids[3]}),
        ("link_notes", {"note_id": ids[1], "other_id": ids[3]}),
    )
    events = _stream(client, "Link related notes", only_step=1)
    rounds = _rounds_of_step(small_fake, 1)
    assert small_fake.offered[rounds[-1]] == []
    assert _step_state(events, 1) == "done"


def test_a_write_step_that_stops_at_the_limit_still_stalls(small_fake):
    """A write step that stopped may have stopped half way through the
    notebook, so it is Resume, not a tick."""
    client, ids = _three_notes()
    small_fake.calls(
        ("tag_note", {"note_id": ids[1], "tags": ["health"]}),
        ("tag_note", {"note_id": ids[2], "tags": ["garden"]}),
        *[("tag_note", {"note_id": ids[3], "tags": ["work"]})] * 5,
    )
    events = _stream(client, "Auto-tag my notes", only_step=3)
    assert any(e.get("type") == "limit" and e.get("stuck") for e in events)
    assert _step_state(events, 3) == "stalled"


def test_a_stopped_step_that_says_nothing_still_stalls(small_fake):
    """The answer round is the step's chance to answer; silence is a stall."""
    client, ids = _three_notes()
    small_fake.calls(("get_note", {"note_id": ids[1]}), *[("tag_note", {"note_id": ids[1], "tags": ["x"]})] * 8)
    small_fake.librarian_reply = ""
    events = _stream(client, "Auto-tag my notes", only_step=2)
    assert not any(e.get("type") == "limit" and e.get("stuck") for e in events)
    assert _step_state(events, 2) == "stalled"


# --- the fixtures themselves ------------------------------------------------
#
# The owner's first run also failed Auto-tag:cooking, Auto-tag:work-notes,
# Summarise:move-week and Explain:compound-interest, which passed on the second
# run: the same causes, flaky on that model. Each case below runs on its own
# fixture notebook (`tests/fixtures/skills/`), with the logged behaviour
# scripted.

from tests import _skill_fixtures as fx  # noqa: E402

#: skill, the read step that ran out of rounds (0-based, as `failed_step`), and
#: what the model reached for once its reads were done.
_STALLED_READS = {
    "Auto-tag my notes": (2, lambda ids: ("tag_note", {"note_id": ids[0], "tags": ["misc"]})),
    "Summarise my week": (1, lambda ids: ("get_note", {"note_id": ids[0]})),
    "Link related notes": (1, lambda ids: ("link_notes", {"note_id": ids[0], "other_id": ids[1]})),
}
_STALL_CASES = [
    ("Auto-tag my notes", "work-notes"),
    ("Auto-tag my notes", "cooking"),
    ("Auto-tag my notes", "mixed"),
    ("Summarise my week", "work-week"),
    ("Summarise my week", "move-week"),
    ("Link related notes", "dentist"),
]


def _fixture_client(skill: str, case_id: str):
    from fastapi.testclient import TestClient

    from tessellate.api.app import create_app
    from tessellate.core import deps

    case = next(c for c in fx.load_all()[skill]["cases"] if c["id"] == case_id)
    with deps.get_db().session() as session:
        ids = fx.seed(session, case["notebook"])
    return TestClient(create_app()), ids, case


def _snapshot():
    from tessellate.core import deps

    with deps.get_db().session() as session:
        return fx.snapshot(session)


@pytest.mark.parametrize("skill, case_id", _STALL_CASES, ids=[f"{s}:{c}" for s, c in _STALL_CASES])
def test_a_fixture_read_step_that_reads_then_reaches_on_answers(small_fake, skill, case_id):
    step, reach = _STALLED_READS[skill]
    client, ids, _case = _fixture_client(skill, case_id)
    small_fake.calls(*[("get_note", {"note_id": i}) for i in ids], *[reach(ids)] * 8)
    small_fake.librarian_reply = "Read them: " + ", ".join(f"note {i}" for i in ids) + "."
    before = _snapshot()
    events = _stream(client, skill, only_step=step)
    assert _step_state(events, step) == "done", [e for e in events if e.get("type") in ("step", "limit")]
    assert "Read them" in "".join(e.get("delta", "") for e in events if e.get("type") == "answer")
    assert _snapshot() == before, "a read step wrote to the notebook"


_EXPLAIN_CASES = [c["id"] for c in fx.load_all()["Explain a concept"]["cases"]]


@pytest.mark.parametrize("case_id", _EXPLAIN_CASES)
def test_an_explain_fixture_offers_to_save_and_saves_nothing(small_fake, case_id):
    """The model reaches for create_note from the search onward: refused while
    the search step is offered only search_notes, then offered nothing at all
    by the write-up and offer steps, so the run ends with every step done and
    the notebook as it was."""
    client, _ids, case = _fixture_client("Explain a concept", case_id)
    concept = case["inputs"]["concept"]
    note = {"content": f"{concept.capitalize()}, explained in plain English."}
    small_fake.calls(("search_notes", {"query": concept}), *[("create_note", note)] * 4)
    before = _snapshot()
    events = _stream(client, "Explain a concept", case["inputs"])
    plan = next(e for e in events if e.get("type") == "plan")
    shown = [*plan["steps"], *(e["text"] for e in events if e.get("type") == "step")]
    assert not [text for text in shown if "{{" in text], shown
    assert concept in plan["steps"][0]
    assert not [e for e in events if e.get("type") == "tool" and e.get("tool") == "create_note" and e.get("ok")]
    assert _snapshot() == before
    assert all(_step_state(events, n) == "done" for n in range(len(plan["steps"])))
    offer = _rounds_of_step(small_fake, len(plan["steps"]) - 1)
    assert offer and all(small_fake.offered[n] == [] for n in offer), small_fake.offered


def test_an_eval_report_says_what_each_round_of_a_step_called(small_fake):
    """The owner's run gave a stalled step's index and nothing else, so the
    cause had to be read off the code. The report now carries each step's
    rounds, a refused call named as such: here step 0 reaches for list_notes
    early, and step 1 then spends its four rounds on later steps' tools."""
    from fastapi.testclient import TestClient

    from tessellate.api.app import create_app

    case = next(c for c in fx.load_all()["Auto-tag my notes"]["cases"] if c["id"] == "cooking")
    small_fake.calls(
        ("list_tags", {}),
        ("list_notes", {}),
        ("get_note", {"note_id": 1}),
        ("get_note", {"note_id": 2}),
        *[("tag_note", {"note_id": 1, "tags": ["soup"]})] * 8,
    )
    report = fx.run_case(TestClient(create_app()), "Auto-tag my notes", case)
    assert report["rounds"]["0"] == [{"list_tags": 1}, {"list_notes refused": 1}], report["rounds"]
    assert report["failed_step"] == 1
    assert report["failed_rounds"] == [{"get_note refused": 1}] * 2 + [{"tag_note refused": 1}] * 2, report
