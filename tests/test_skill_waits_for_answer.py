"""A step that asks the person something waits for the answer (L-chat-10100).

Without this the run went straight on: "Interview me about an idea" ran all
five steps and saved a note with nobody answering.
"""

from __future__ import annotations

from tessellate.ai import agent
from tessellate.ai.skill_runner import run_skill
from tessellate.core import deps

INTERVIEW = {
    "name": "Interview",
    "steps": ["Ask me one open question about gardens", "Say what you heard"],
}


def _run(monkeypatch, skill, turns, **kwargs):
    asked: list[str] = []

    def fake(*args, **kw):
        asked.append(str(args) + str(kw))
        return iter(turns.pop(0))

    monkeypatch.setattr(agent, "run_agent", fake)
    with deps.get_db().session() as session:
        events = list(run_skill(session, skill, {}, [], deps.get_model_manager(), None, small_model=False, **kwargs))
    return events, asked


def _says(text):
    return [{"type": "answer", "delta": text}]


def test_a_question_in_plain_words_pauses_before_the_next_step(app_state, monkeypatch):
    events, asked = _run(monkeypatch, INTERVIEW, [_says("What draws you to gardens?")])
    result = events[-1]
    assert len(asked) == 1
    assert (result["paused"], result["waiting"], result["stopped_at"]) == (True, True, 1)


def test_the_ask_card_pauses_too(app_state, monkeypatch):
    events, asked = _run(monkeypatch, INTERVIEW, [[{"type": "ask", "question": "Why?", "options": []}]])
    assert len(asked) == 1
    assert (events[-1]["waiting"], events[-1]["stopped_at"]) == (True, 1)


def test_a_last_step_that_asks_waits_on_that_step(app_state, monkeypatch):
    skill = {"name": "Save", "steps": ["Write it up, asking me before saving"]}
    events, _ = _run(monkeypatch, skill, [_says("Shall I save it?")])
    assert (events[-1]["waiting"], events[-1]["stopped_at"]) == (True, 0)
    assert {e["state"] for e in events if e["type"] == "step"} == {"running", "waiting"}


def test_a_question_nobody_asked_for_does_not_pause(app_state, monkeypatch):
    skill = {"name": "Report", "steps": ["Summarise my notes", "Say what is missing"]}
    events, asked = _run(monkeypatch, skill, [_says("Three notes. Want more?"), _says("Nothing.")])
    assert len(asked) == 2
    assert events[-1]["waiting"] is False and events[-1]["paused"] is False


def test_a_step_told_not_to_ask_does_not_pause(app_state, monkeypatch):
    skill = {"name": "Read", "steps": ["Check my notes, so you don't ask me to repeat myself", "Say what you found"]}
    events, asked = _run(monkeypatch, skill, [_says("Anything else?"), _says("Done.")])
    assert len(asked) == 2


def test_the_typed_answer_reaches_the_resumed_step(app_state, monkeypatch):
    events, asked = _run(monkeypatch, INTERVIEW, [_says("You like the quiet.")], start_at=1, manual_note="the quiet")
    assert "the quiet" in asked[0]
    assert events[-1]["waiting"] is False
