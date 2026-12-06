"""A topic answer covers the notes on its topic (L-chat-308).

The owner, 2026-12-06, model off, "classes and study notes": the answer said
"You have two notes about classes study.", cited two of eleven Courses & Study
notes, never named the note that sets out the semester (one IT subject and
three Design subjects), and said "Nothing yet on assessments or due dates"
over two notes about assignments. The follow-up chip asked the same question
again.

Fixed clock: Sunday 6 December 2026, 10:00.
"""

from __future__ import annotations

import re
from datetime import datetime

import pytest

from tessellate.core import clock
from tessellate.entry import manager
from tests._clock import pin_clock
from tests.test_composer_route_688 import _ask

NOW = datetime(2026, 12, 6, 10, 0)
TODAY = NOW.date()
ASKED = "classes and study notes"
STUDY = "Courses & Study"


@pytest.fixture(autouse=True)
def _fixed_now(monkeypatch):
    pin_clock(monkeypatch, NOW)
    monkeypatch.setattr(clock, "today", lambda: TODAY)


#: The owner's notebook, shortened: (content, made, category, tags).
NOTES = [
    ("Cloud lectures\n\nWent to three cloud computing lectures today, containers and orchestration.", "2026-08-05T15:00", STUDY, ["uni"]),
    ("Design class\n\nHad design class for prototyping, paper prototypes of the app.", "2026-08-07T13:00", STUDY, ["uni", "design"]),
    ("This semester\n\nThis semester at university I am doing one IT subject and three Design subjects.", "2026-07-21T09:00", STUDY, ["uni"]),
    ("Uni days\n\nMy uni days are Tuesday and Thursday this semester.", "2026-07-22T09:00", STUDY, ["uni"]),
    ("Uni is done\n\nUni is done for the year, the final assignment was due on friday at 3:30am.", "2026-10-30T10:00", STUDY, ["uni"]),
    ("CAB432 slides\n\nLecture slides for CAB432 on LLM agents, saved as a PDF.", "2026-09-10T11:00", STUDY, ["cab432"]),
    ("Lock in\n\nI need to lock-in for my assignments this week.", "2026-10-12T20:00", STUDY, ["uni"]),
    ("Cloud computing\n\nCloud computing is renting compute and storage from a provider over the internet.", "2026-08-12T10:00", STUDY, ["cab432"]),
    ("Studio critique\n\nDesign studio critique went well, the tutor liked the colour work.", "2026-08-20T14:00", STUDY, ["design"]),
    ("Tutorial\n\nCAB432 tutorial on Docker compose and scaling.", "2026-08-26T11:00", STUDY, ["cab432"]),
    ("Library session\n\nStudied in the library for three hours for the design theory reading.", "2026-09-02T16:00", STUDY, ["uni"]),
    ("Golf\n\nPlayed nine holes with Dad.", "2026-11-03T10:00", "Sport", ["golf"]),
    ("Groceries\n\nMilk, eggs and rice.", "2026-11-20T09:00", "Errands", []),
]


@pytest.fixture
def notebook(session):
    made = {}
    for content, when, category, tags in NOTES:
        entry = manager.create_entry(session, content, category_name=category, tags=tags)
        entry.created_at = entry.updated_at = datetime.fromisoformat(when)
        session.commit()
        manager.record_dates(session, entry, now=entry.created_at)
        session.commit()
        made[content.split("\n", 1)[0]] = entry.id
    return made


def _said(client) -> dict:
    return _ask(client, ASKED, history=[])


def _cited(out: dict) -> set[int]:
    return {r.get("note_id") for e in out.get("grounding", []) for r in e.get("sentences") or []}


def test_a_topic_answer_tells_every_note_on_it(client, notebook):
    out = _said(client)
    study = {made for title, made in notebook.items() if title not in ("Golf", "Groceries")}
    assert study <= _cited(out) and not {notebook["Golf"], notebook["Groceries"]} & _cited(out), (out["text"], _cited(out))
    assert out["text"].startswith("You have eleven notes about classes and study"), out["text"]


def test_the_note_that_sets_out_the_topic_is_told_by_what_it_says(client, notebook):
    said = _said(client)["text"]
    assert "one IT subject and three Design subjects" in said.split("\n\n")[1], said
    assert "you wrote “This semester”" not in said, said


def test_a_named_facet_a_note_holds_is_never_missing(client, notebook):
    said = _said(client)["text"]
    assert "Nothing yet on" not in said and "assignments" in said, said


def test_the_topic_is_said_as_it_was_typed(client, notebook):
    said = _said(client)["text"]
    assert "classes and study" in said and "classes study" not in said, said


def test_no_next_question_repeats_the_question(client, notebook):
    asks = [str(n).lower().rstrip("?") for e in _said(client).get("grounding", []) for n in e.get("next") or []]
    assert asks and ASKED not in asks, asks


def test_a_quote_cut_at_its_first_sentence_is_closed():
    from tessellate.ai.composer_story import _clause

    got = _clause("you wrote “Uni is done. The final assignment was due on friday”", "Uni is done", "Uni is done")
    assert got.count("“") == got.count("”"), got


@pytest.mark.parametrize(("question", "words", "either"), [
    ("classes and study notes", ["classes", "study"], True),
    ("cooking or baking", ["cooking", "baking"], True),
    ("study notes for class", ["study", "class"], False),
])
def test_two_topics_joined_by_and_are_either(question, words, either):
    from tessellate.ai import composer
    from tessellate.ai.composer_digest_members import joined

    assert joined(question, [composer._stem(w) for w in words]) is either


@pytest.mark.parametrize(("question", "terms", "said"), [
    ("classes and study notes", ["classes", "study"], "classes and study"),
    ("tell me about golf, gym and running", ["golf", "gym", "running"], "golf, gym and running"),
    ("cloud lectures", ["cloud", "lectures"], "cloud lectures"),
])
def test_a_topic_of_two_words_keeps_its_and(question, terms, said):
    from tessellate.ai.composer_digest_members import _terms_as_typed

    assert _terms_as_typed(question, terms) == said


def test_a_model_is_handed_every_note_on_the_topic(ai_client, fake_ollama, notebook):
    """Decision 75: the notes the composer tells are the model's."""
    _ask(ai_client, ASKED, use_tools=False, history=[])
    rounds = [*fake_ollama.chat_calls[-1:], *fake_ollama.tool_rounds[-1:]]
    sent = "\n".join(str(m.get("content") or "") for messages in rounds for m in messages)
    for line in ("one IT subject and three Design subjects", "lock-in for my assignments", "Uni is done for the year", "paper prototypes"):
        assert line in sent, (line, sent[-900:])
    assert "Played nine holes" not in sent, sent[-900:]
