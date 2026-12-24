"""Composer audit 2026-12-12 row 16 (LEDGER L-chat-485): summaries did not
summarise. "summarise my week" gave counts and note names and nothing the week
held; a topic summary said "Only a title, nothing more to say." and a
"**Changed my mind:**" label; "summarise my social skills notes" gave one note
of five; an overview's "where you landed" took the older decision a later note
reversed. Each answer is read in its assertion. Fixed clock."""

from __future__ import annotations

import pytest

#: The module moved inside the composer (tests/test_composer_boundary.py); what it says is unchanged.
from tessellate.ai import composer_happened as review_happened
from tests._clock import pin_clock
from tests._seed_composer_1212 import NOW, seed
from tests.test_chat_quiz_route_l283 import _chat


@pytest.fixture
def book(client, session, monkeypatch):
    pin_clock(monkeypatch, NOW)
    seed(session)
    return client


def test_the_week_says_what_happened_before_its_counts(book):
    said = _chat(book, "summarise my week")["text"]
    assert said.startswith(
        "This week: Dana asked for a plan by 20 December and you decided to hire a contractor for testing ([1:1 with Dana](#/notes/32)); "
        "you slept 5 hours and felt awful all day ([“Slept 5 hours, felt awful all…”](#/notes/12)); "
        "launch moves to 15 January and export moves to January ([Project sync](#/notes/17)); "
        "Raj is blocked on the API keys and Dana wants the Q4 report draft by Wednesday ([Standup notes](#/notes/8))."
    ), said
    assert said.index("This week:") < said.index("You wrote four notes this week")


def test_what_happened_is_people_decisions_amounts_and_done_items():
    notes = [
        {"created_at": "2026-12-08T10:00", "content": "Standup notes\nRaj is blocked on the API keys."},
        {"created_at": "2026-12-09T10:00", "content": "# Shopping\n\n- [ ] milk\n- [ ] bread"},
        {"created_at": "2026-12-10T10:00", "content": "Rent goes up to $1,950 in January."},
    ]
    said = review_happened.happened(notes, ["Pay rent"], "this week")
    #: Newest first; a list of boxes is what is left, not what happened; a name line is no clause.
    assert said == "This week: rent goes up to $1,950 in January; Raj is blocked on the API keys (Standup notes). You ticked off Pay rent."
    assert review_happened.happened([], [], "this week") == ""


def test_a_one_line_note_in_a_topic_summary_is_its_name_not_only_a_title(book):
    said = _chat(book, "summarise my cloud notes")["text"]
    assert "Only a title" not in said, said
    assert "- [**“Service models: IaaS, PaaS and SaaS”**](#/notes/" in said, said


def test_changed_my_mind_is_a_clause_not_a_label(book):
    said = _chat(book, "summarise work")["text"]
    assert "**Changed my mind:**" not in said, said
    assert "you changed your mind: you use Postgres, not MongoDB, for the reporting service." in said, said


def test_my_x_notes_summarises_every_note_of_the_set_defining_note_first(book):
    said = _chat(book, "summarise my social skills notes")["text"]
    assert said.startswith("5 notes match."), said
    lines = [line for line in said.splitlines() if line.startswith("- ")]
    assert lines[0].startswith("- [**The Complete Social Skills Guide**]"), said
    for name in ("Ice Breakers", "Follow up on what people told", "Eye contact", "Small talk is a skill"):
        assert name in said, (name, said)


def test_where_you_landed_is_the_newest_decision(book):
    said = _chat(book, "what do I know about the reporting service")["text"]
    assert said.startswith("You changed your mind: you use Postgres, not MongoDB, for the reporting service."), said
    assert "**Where you landed:** you decided to use MongoDB" not in said, said


def test_a_one_line_note_summarised_alone_is_said_whole(book):
    said = _chat(book, "summarise the reporting service")["text"]
    assert not said.endswith(": ."), said
    assert said.endswith("here it is whole: Changed my mind: we use Postgres, not MongoDB, for the reporting service."), said


def test_an_idea_a_musing_or_a_pros_list_is_not_what_happened():
    #: The month's lead said "idea: a bike route ... about 8 km; thinking about whether to move to a four day
    #: week and pros: more time for running": a labelled idea, a weighing and a list label are no event (hub, 12-13).
    notes = [
        {"created_at": "2026-12-03T10:00", "content": "Sara raised a risk about the timeline."},
        {"created_at": "2026-12-04T10:00", "content": "Thinking about whether to move to a four day week.\n\nPros: more time for running and baking\n\nCons: pay cut"},
        {"created_at": "2026-12-05T10:00", "content": "Idea: a bike route along the river to work, about 8 km."},
        {"created_at": "2026-12-06T10:00", "content": "Changed my mind: we use Postgres, not MongoDB, for the reporting service."},
    ]
    said = review_happened.happened(notes, [], "this month")
    assert said == (
        "This month: you changed your mind: you use Postgres, not MongoDB, for the reporting service; "
        "Sara raised a risk about the timeline."
    ), said


def test_a_fragment_with_no_verb_is_not_what_happened():
    """Audit a2 (22 December): a bill, a book title, a rating and a to-do were joined into a line that said nothing."""
    texts = [
        "rent 1,450 due on the 1st", "Electricity bill 86.20 in November", "Anarres vs Urras, two worlds in Le Guin",
        "rated 5 of 5 by Marcus Aurelius fans", "talk to Marcus about the Berlin prototype", "Slugs ate the lettuce near Berlin.",
    ]
    notes = [{"created_at": f"2026-12-0{i + 1}T10:00", "content": text} for i, text in enumerate(texts)]
    #: One line out of a whole period is no account of it since b16bfe44cf.
    assert review_happened.happened(notes, [], "this week") == ""
    notes.append({"created_at": "2026-12-07T10:00", "content": "Sara raised a risk about the timeline."})
    assert review_happened.happened(notes, [], "this week") == "This week: Sara raised a risk about the timeline; Slugs ate the lettuce near Berlin."


def test_a_tie_for_second_place_names_only_the_first_category():
    """Seven categories on six each are no "then"."""
    from tessellate.ai import composer_voice

    def said(*counts: int) -> str:
        views = [type("W", (), {"note": {"category": f"C{i}"}, "id": i})() for i, n in enumerate(counts) for _ in range(n)]
        out: list[str] = []
        voice = type("V", (), {})()
        voice.t = lambda key, *a: (out.append(key), voice)[1]
        voice.m = voice.t
        voice.filed = lambda name, _id: (out.append(name), voice)[1]
        composer_voice._review_filed(voice, views)  # noqa: SLF001
        return " ".join(out)

    assert "v_review_then" not in said(7, 6, 6, 6) and "C1" not in said(7, 6, 6, 6)
    assert said(6, 6, 6) == ""
    assert "v_review_then" in said(7, 6, 5)
