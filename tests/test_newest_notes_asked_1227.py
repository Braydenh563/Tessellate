"""The newest notes, asked for in any order of words, and with something more asked of them.

"Which twelve notes did I add last" and "my freshest dozen notes" were read by nobody: with a model up a small one
listed a category called "add" and said it did not exist. And "my last dozen notes, and tell me what they share" was
answered with the list alone even with a model up to say the rest.
"""

from __future__ import annotations

import pytest

from tessellate.ai import note_recency, toolwords
from tests import _seed_composer_1212 as base
from tests._clock import pin_clock


@pytest.fixture
def seeded(app_state, session, monkeypatch):
    pin_clock(monkeypatch, base.NOW)
    base.seed(session)
    base.seed_reminders(session)
    session.commit()
    return session


def _events(session, ask: str, **how) -> list[dict]:
    from tessellate.api.chat_extra import record_events

    return record_events(session, ask, now=base.NOW, **how) or []


@pytest.mark.parametrize(
    "ask",
    [
        "Which twelve notes did I add last, newest at the top?",
        "which 12 notes have I written last",
        "Put my freshest dozen notes side by side for me.",
        "show my freshest 12 notes",
    ],
)
@pytest.mark.parametrize("how", [{}, {"for_model": True}, {"model_up": True}])
def test_the_newest_notes_are_the_same_rows_however_they_are_asked_for(seeded, ask, how):
    rows = [r["_note"] for r in _events(seeded, "the last 12 notes I wrote")[0]["result"]["rows"]]
    events = _events(seeded, ask, **how)
    assert events and [r["_note"] for r in events[0]["result"]["rows"]] == rows
    assert any(e.get("layout", {}).get("kind") == "cards" for e in events)


def test_the_freshest_bread_is_no_list_of_notes(seeded):
    assert note_recency.order_first("what is the freshest bread recipe") == "what is the freshest bread recipe"
    assert _events(seeded, "what's the freshest bread recipe?") == []


MORE = [
    "Look at my last dozen notes and tell me what they share.",
    "Take the last 10 notes I wrote, then pick the one I should finish first.",
    "My newest eight notes: which of them belong together, and why?",
]


@pytest.mark.parametrize("ask", MORE)
def test_more_than_a_list_is_the_models_with_the_rows_handed_to_it(seeded, ask):
    assert toolwords.named_move(ask) == "read_records"
    assert _events(seeded, ask, model_up=True) == []
    assert _events(seeded, ask), "with no model the rows are still shown"
    assert _events(seeded, ask, for_model=True), "the tool reads the words it is asked in"


@pytest.mark.parametrize("ask", ["the last 12 notes I wrote", "my last 5 notes about work and running", "my newest three notes, please", "what did I say about running?"])
def test_a_plain_list_names_no_tool(ask):
    assert toolwords.named_move(ask) is None


def test_the_tool_hands_over_what_the_notes_say_and_not_their_names_alone(seeded):
    from tessellate.ai.tools import tool_records

    read = tool_records._read_records(seeded, {"question": MORE[0]})
    rows = read["rows"]
    assert read["answer"] == "Your twelve newest notes:", "the rows are sent once"
    assert read["note_to_model"] == tool_records.MORE_ASKED
    assert tool_records._read_records(seeded, {"question": "the last 12 notes I wrote"})["note_to_model"] == tool_records.KEEP_FIGURES
    assert len(rows) == 12 and all(r["id"] and r["text"] for r in rows)
    assert "deadlift" in next(r for r in rows if "deadlift" in r["title"].lower())["text"]
    assert sum(len(r["text"]) for r in rows) <= tool_records.WORDS_CHARS + 12


@pytest.mark.parametrize("ask", MORE)
def test_the_second_job_is_no_subject_to_search_for(ask):
    recent = note_recency.recency(ask)
    assert recent.said_count and recent.subject == ""
    about = note_recency.recency("Take my last 3 notes about golf, then pick the one to finish first")
    assert (about.count, about.subject) == (3, "golf")


def test_the_tool_is_asked_what_the_person_asked():
    """A small model filled the argument with a question of its own."""
    from tessellate.ai import agent

    asked = [{"role": "user", "content": f"(notes)\n\nMy request: {MORE[0]}"}]
    assert agent._tidied_arguments("read_records", {"question": "What is the best trip you have taken?"}, asked) == {"question": MORE[0]}
    other = [{"role": "user", "content": "My request: which category has the most notes?"}]
    assert agent._tidied_arguments("read_records", {"question": "notes per category"}, other) == {"question": "notes per category"}
