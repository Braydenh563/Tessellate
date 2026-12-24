"""A clause slot never takes an imperative, a title or a clipped preview (L-chat-753, deep audit composer C-25), and a
decision is not offered under an answer that was not about a decision. Fixed clock."""

from __future__ import annotations

from tests._clock import pin_clock
from tests._seed_chat8 import NOW, seed
from tests.test_chat_quiz_route_l283 import _chat
from tessellate.entry import manager

TRIP = "# Trip\n\nGoing with Jess and Tom from 15 to 18 January. Decided to go with the cheaper hotel. I owe Tom 40 dollars for the tickets."


def _seeded(session, monkeypatch):
    pin_clock(monkeypatch, NOW)
    seed(session)
    manager.create_entry(session, TRIP, category_name="Personal")
    session.commit()


def test_what_i_owe_is_not_followed_by_where_you_landed(client, session, monkeypatch):
    _seeded(session, monkeypatch)
    said = _chat(client, "what do I owe Tom")["text"]
    assert "owe Tom 40 dollars" in said and "Where you landed" not in said, said


def test_a_decision_question_still_says_where_you_landed(client, session, monkeypatch):
    _seeded(session, monkeypatch)
    said = _chat(client, "what did I decide about the trip")["text"]
    assert "cheaper hotel" in said, said


#: Frames a title, task or clipped preview was glued into: "planned to Book a lesson", "has mention it", doubled nouns.
_GLUED = [
    r"\b(?:planned|wanted|going|need|needs|needed|had|have|has|decided|hoped) to [A-Z][a-z]+ (?:a|an|the|my|your|our|it)\b",
    r"\bhas (?:mention|book|buy|call|fix|email|renew|pay)\b",
    r"\b(\w+) \1\b(?! (?:had|that))",
    r"\bnotes? about \w+ notes?\b",
    r"\bmade (\d+) things \1\b",
]
_ASKS = ["what do I owe Tom", "what do I know about gym notes", "tell me about the cafe idea", "what have I been up to with golf",
         "what did I plan to do about golf", "what do I know about the trip", "what is left to do", "what did I write this week"]


def test_no_composed_answer_glues_a_title_or_task_into_a_clause(client, session, monkeypatch):
    import re

    _seeded(session, monkeypatch)
    for content, category in (("# Golf lesson\n\nBook a golf lesson with Sam. Fix the driver slice.", "Personal"), ("# Gym notes\n\nSkipped the gym twice on 10 November. Gym notes for the week.", "Personal"),
                              ("# Cafe idea\n\nIdea for the cafe: a loyalty card. Mention it to Karen.", "Work"), ("# Golf\n\nStarted playing golf in March. Spent 85 dollars on golf balls.", "Personal")):
        manager.create_entry(session, content, category_name=category)
    session.commit()
    for ask in _ASKS:
        said = _chat(client, ask)["text"]
        for pattern in _GLUED:
            assert not re.search(pattern, said), (ask, pattern, said)


def test_who_teaches_is_answered_by_the_note_naming_the_teacher_not_a_miss(client, session, monkeypatch):
    """L-chat-751 (deep audit composer C-23): a miss line is never followed by the sentence that answers."""
    _seeded(session, monkeypatch)
    manager.create_entry(session, "# IT subjects\n\nThe IT subject is Database Systems with Dr Patel.", category_name="Uni")
    session.commit()
    said = _chat(client, "who teaches database systems")["text"]
    assert "Dr Patel" in said, said
    assert said.startswith("The IT subject is Database Systems with Dr Patel") and "Nothing in these notes answers that" not in said, said


def test_a_weekly_time_is_said_as_the_habit_never_as_a_day_gone(client, session, monkeypatch):
    """L-chat-752 (deep audit composer C-24): "I play golf Saturday at 9am" is no calendar day, so not "Yesterday, you play golf"."""
    _seeded(session, monkeypatch)
    manager.create_entry(session, "# Golf\n\nI play golf Saturday at 9am.", category_name="Personal")
    session.commit()
    said = _chat(client, "when do I play golf")["text"]
    assert "Saturday" in said and "9am" in said and "Yesterday" not in said and "20 December" not in said, said
