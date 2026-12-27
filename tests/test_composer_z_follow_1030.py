"""Composer audit 2026-10-30, class 10 (docs/roadmap/agent-remaining/audit-1030-composer.md):
a follow-on keeps its subject, and every demonstrative is the open note."""

from __future__ import annotations

import pytest

from tessellate.ai import cite_marks

from tests import _seed_1030 as seed_1030


@pytest.fixture
def ask(client, session, monkeypatch):
    seed_1030.seed(session)
    return seed_1030.asker(client, monkeypatch)


@pytest.mark.parametrize(("open_id", "question", "lead"), [
    # Z54: this, here and it are the open note, not a search.
    (1, "what is this note about", "Your Lisbon trip note, in five points"),
    (1, "what's in here", "Your Lisbon trip note, in five points"),
    (12, "explain this", "Your Tom note"),
    (1, "describe this note", "Your Lisbon trip note"),
    (1, "tell me more", "Your Lisbon trip note"),
    (34, "who is this about", "This note does not name anyone"),
    # Z55: a note that is only a title says so from every path.
    (34, "summarise this", "Your note “Weekend plans” is only a title so far"),
    (35, "what is in this note", "Your note “Ideas” is only a title so far"),
    # A title-less one-liner is said once, not named by its own words.
    (22, "summarise this", "This note, from 27 October, says: Need to call the bank about the card"),
    # Z33: state words about the open checklist are the note's.
    (2, "what is not done yet", "Still open here: Charger"),
    (2, "how many are left", "What is left in this note: Charger"),
    (2, "what have I done", "Done so far: Passport and Euros"),
    (32, "what's still open", "What is left in this note: Renew passport"),
    (13, "what do I need to bring", "This note does not keep a checklist, but it says: Bring the insurance card"),
])
def test_the_open_note_answers_questions_that_point_at_it(ask, open_id, question, lead):
    said, _ = ask(question, open_id=open_id)
    #: Moved from the base: a named note is now a link to it (the CHANGELOG line "an answer names the note it speaks of").
    assert cite_marks.plain(said).startswith(lead), said


def _turn(question, said, label):
    return {"question": question, "answer": said, "objects": [label]}


@pytest.mark.parametrize(("question", "expect", "absent"), [
    ("how much does it cost", "Flights cost $420", "Renewal"),
    ("when is it", "14 November", None),
    ("what did we decide about it", None, "Renewal"),
])
def test_z53_a_follow_on_keeps_the_note_the_last_answer_led_with(ask, question, expect, absent):
    first, _ = ask("what do I know about Lisbon")
    said, _ = ask(question, history=[_turn("what do I know about Lisbon", first, "Lisbon trip")])
    assert expect is None or expect in said, said
    assert absent is None or absent not in said, said


def test_z53_a_question_with_a_subject_of_its_own_is_not_pulled_back(ask):
    first, _ = ask("what do I know about Lisbon")
    said, _ = ask("how much is the rent", history=[_turn("what do I know about Lisbon", first, "Lisbon trip")])
    assert "$1,200" in said, said


@pytest.mark.parametrize(("first", "then", "lead"), [
    ("what is on 4 November", "what time", "Dentist appointment on 4 November 2026 at 9:30"),
    ("what is on 4 November", "when is it", "Dentist appointment on 4 November 2026"),
    #: The opener is the salt's pick and was reworded again in fc7-1110 (F7), so the item is the check,
    #: not the lead-in before it.
    ("what is on saturday", "who is it with", "Coffee with Anna"),
])
def test_z53_a_follow_on_after_a_date_list_keeps_its_first_item(ask, first, then, lead):
    """A date list cites no sources; the links it wrote name what it was about."""
    said = ask(first)[0]
    said2 = ask(then, history=[{"question": first, "answer": said}])[0]
    assert f": {lead}" in said2, said2


def test_z53_a_turn_without_sources_is_named_by_the_links_in_its_answer():
    from tessellate.api.chat_request import ChatTurn

    turn = ChatTurn(question="q", answer="- Dentist on 4 November. ([Dentist](#/notes/13))\n- [**Diary: Saturday 25 October**](#/notes/37)")
    assert turn.objects == ["Dentist", "Diary"]
    assert ChatTurn(question="q", answer="no links", objects=["Kept"]).objects == ["Kept"]


@pytest.mark.parametrize(("asked", "carried"), [
    ("what is on 4 November", False),
    ("how much is rent", False),
    ("what does she like", True),
    ("tell me more about Sara", True),
])
def test_z52_the_last_topic_is_carried_only_to_a_question_with_no_subject_of_its_own(asked, carried):
    from tessellate.ai import composer_aware

    aw = composer_aware.build(tab="ask", topic="Sara")
    said = composer_aware.closing(aw, "seed", asked=asked, related=False)
    assert bool(said) is carried, said
    assert not carried or "Sara" in said, said


def test_z52_a_topic_keeps_the_capital_it_was_typed_with():
    from tessellate.api.chat_said import _chat_topic

    assert _chat_topic([{"question": "tell me about Sara", "answer": "Sara is your sister."}]) == "Sara"
