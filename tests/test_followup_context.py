"""L-chat-825: a follow-up that needs no new retrieval does not re-send the bodies of notes the last
answer already named. Measured on the agent prompt with a fixed history; no model runs (the prompt is
built, not sent), so the effect on a real model's answers is unverified."""

from __future__ import annotations

from tessellate.ai import agent_turn, followup_context

BODY = "The valve was replaced on 3 May and the engineer noted the pressure gauge reads high. " * 20  # ~1,700 chars
NOTES = [
    {"id": 1, "content": f"Boiler service. MARK-A {BODY[:500]} TAIL-A {BODY}"},
    {"id": 2, "content": f"Kiln log. MARK-B {BODY[:500]} TAIL-B {BODY}"},
    {"id": 3, "content": f"Garden plan. MARK-C {BODY[:500]} TAIL-C {BODY}"},
]
ANSWER = "Your boiler was serviced in May and the valve was replaced."


def _history(objects=("Boiler service",)):
    turn = {"question": "what do I know about the boiler", "answer": ANSWER}
    if objects:
        turn["objects"] = list(objects)
    return [turn]


def _prompt(question, history, notes=NOTES):
    messages = agent_turn.build_agent_messages(question, [dict(n) for n in notes], history=history)
    return messages, messages[-1]["content"]


def test_a_back_reference_follow_up_is_recognised():
    assert followup_context.reuses_last_answer("why?", _history())
    assert followup_context.reuses_last_answer("when was that", _history())
    assert not followup_context.reuses_last_answer("what about the kiln", _history())
    assert not followup_context.reuses_last_answer("tell me more", _history())
    assert not followup_context.reuses_last_answer("why?", [])


def test_the_named_note_travels_short_and_the_rest_whole():
    _, first = _prompt("what do I know about the boiler", None)
    _, again = _prompt("why?", _history())
    assert first.count("TAIL-") == 3  # turn 1 carries every body
    assert again.count("TAIL-") == 2 and "TAIL-A" not in again  # turn 2 repeats only the two the answer did not name
    assert len(again) < len(first) - 600
    assert "get_note(1)" in again  # the cut says how to read the rest


def test_nothing_changes_when_the_follow_up_wants_retrieval_or_the_answer_named_nothing():
    _, whole = _prompt("tell me more", _history())
    _, same = _prompt("tell me more", _history(objects=None))
    assert whole == same
    _, other = _prompt("what about the kiln", _history())
    assert other.count("TAIL-") == 3
    _, unnamed = _prompt("why?", _history(objects=None))
    assert unnamed.count("TAIL-") == 3


def test_the_two_turn_measure():
    """The numbers the ledger row asked for, printed with -s: prompt characters and repeated bodies."""
    _, first = _prompt("what do I know about the boiler", None)
    _, again = _prompt("why?", _history())
    _, before = _prompt("why?", _history(objects=None))
    print(f"turn 1 {len(first)} chars; turn 2 before {len(before)}, after {len(again)}")
    assert len(again) < len(before)
