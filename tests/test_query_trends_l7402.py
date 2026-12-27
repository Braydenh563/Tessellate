"""Trends and vague gaps answered from the notebook's own rows (L-chat-7402): whether notes get longer or more, how goals
compare, what is missing or unfinished, who is known best, the longest title, several notes at random.
Clock: Wednesday 23 December 2026, 10:00."""

from __future__ import annotations

import json
import re
from datetime import datetime

import pytest

from tessellate.core.database import Contact, Goal, GoalItem, Reminder
from tessellate.entry import manager
from tests._chat_acts import ask, events
from tests._clock import pin_clock

NOW = datetime(2026, 12, 23, 10, 0)


@pytest.fixture(autouse=True)
def _fixed_now(monkeypatch):
    pin_clock(monkeypatch, NOW)


def note(session, title, words, when, tags=(), category=None, body="", **columns):
    text = (f"# {title}\n\n" if title else "") + (body or " ".join(["word"] * words))
    entry = manager.create_entry(session, text)
    manager.update_entry(session, entry, tags=list(tags), category_name=category)
    entry.created_at = datetime(*when, 12, 0)
    for name, value in columns.items():
        setattr(entry, name, value)
    session.commit()
    return entry


@pytest.fixture()
def growing(session):
    """Three notes of 10 words in July, and each later month one note more, ten words longer, one tag more."""
    for at, month in enumerate(range(7, 13)):
        for n in range(3 + at):
            note(session, f"Day {month}-{n}", 10 + 10 * at, (2026, month, 2 + n), tags=[f"t{k}" for k in range(at)], category="Work")


def said(client, sentence) -> str:
    line, card = ask(client, sentence)
    assert card is None, card
    return line


@pytest.mark.parametrize("sentence", ["are my notes getting longer", "are my notes getting longer?", "r my notes gettin longer", "have my notes got longer over time", "am i writing longer notes these days"])
def test_notes_getting_longer_is_yes_with_the_figures(client, growing, sentence):
    line = said(client, sentence)
    assert line.startswith(("Yes.", "Taking that as")) and "Yes." in line, line
    #: October to December: 6, 7 and 8 notes of 40, 50 and 60 words; July to September: 3, 4 and 5 of 10, 20 and 30.
    assert "51 words" in line and "against 22" in line, line
    assert "December" in line and "July" in line


def test_getting_shorter_is_no(client, growing):
    assert said(client, "are my notes getting shorter").startswith("No, the opposite.")


@pytest.mark.parametrize("sentence", ["am i writing more or less each month", "am i writing more or less these days", "is my notebook growing", "am i writing more than i used to"])
def test_more_each_month_counts_whole_months(client, growing, sentence):
    line = said(client, sentence)
    #: Whole months only: October and November, 6 and 7, against August and September; December is said to be so far.
    assert re.match(r"(?:More|Yes)\b", line), line
    assert "so far" in line and "| November 2026 | 7 |" in line, line


def test_less_is_no_and_tags_have_a_trend(client, growing):
    assert said(client, "am i writing less than i used to").startswith("No, the opposite.")
    line = said(client, "am i tagging more than i used to")
    assert line.startswith("Yes.") and "tags" in line, line


def test_one_month_is_too_early_to_tell(client, session):
    note(session, "Only", 12, (2026, 12, 3))
    line = said(client, "are my notes getting longer")
    assert "too early" in line.lower() and "1 note" in line


def test_a_subject_has_its_own_trend(client, session, growing):
    for at, month in enumerate((9, 10, 11, 12)):
        for n in range(3):
            note(session, f"Gym {month}-{n}", 80 - 20 * at, (2026, month, 5 + n), tags=["gym"])
    assert said(client, "are my gym notes getting longer").startswith("No, the opposite.")


@pytest.fixture()
def goals(session):
    for title, steps, done in (("Learn Spanish", 4, 3), ("Run 10k", 5, 1), ("Paint the hall", 0, 0)):
        goal = Goal(title=title)
        session.add(goal)
        session.flush()
        for n in range(steps):
            session.add(GoalItem(goal_id=goal.id, text=f"Step {n}", done_at=NOW if n < done else None))
    session.commit()


@pytest.mark.parametrize(("sentence", "first"), [
    ("how do my goals compare", "Learn Spanish"), ("compare my goals", "Learn Spanish"), ("which goal is furthest along", "Learn Spanish"),
    ("which goal is closest to being finished", "Learn Spanish"), ("what goal am i closest to finishing", "Learn Spanish"), ("which goal is furthest behind", "Run 10k"), ("which of my goals needs the most work", "Run 10k"),
])
def test_goals_are_compared_by_their_steps(client, goals, sentence, first):
    line = said(client, sentence)
    assert first in line.split("\n")[0], line
    assert "3 of 4" in line and "75%" in line and "1 of 5" in line, line
    assert "Paint the hall" in line and "no steps" in line


def test_a_second_question_is_still_the_notebooks(client, growing, goals):
    """In a running chat "how do my goals compare" opened the Guide, which has it as an example (seen live)."""
    before = [{"question": "are my notes getting longer", "answer": "Yes.", "used": "notes"}]
    for sentence, words in (("how do my goals compare", "3 of 4"), ("am i writing more or less each month", "so far"), ("longest title", "characters")):
        line, _ = ask(client, sentence, before)
        assert words in line and "Where:" not in line, line


@pytest.mark.parametrize("sentence", ["how do my goals compare", "what are my notes missing", "who do i have more details for", "3 random notes"])
def test_they_are_labelled_as_from_the_notes(client, gaps, goals, sentence):
    used = [e["used"] for e in events(client, sentence) if e.get("type") == "source"]
    assert used == ["notes"], used


def test_no_goals_is_said(client, session):
    assert "no goals" in said(client, "how do my goals compare").lower()


@pytest.fixture()
def gaps(session):
    note(session, "Filed", 12, (2026, 12, 1), tags=["home"], category="Home")
    note(session, "Loose", 12, (2026, 12, 2))
    note(session, "Half", 5, (2026, 12, 3), tags=["home"])
    note(session, "Shell", 0, (2026, 12, 4), tags=["home"], category="Home", body=" ")
    note(session, "Jobs", 0, (2026, 12, 5), tags=["home"], category="Home", body="- [ ] Buy paint\n- [ ] Call Tom\n- [x] Sweep")
    note(session, "Secret", 5, (2026, 12, 6), is_private=True)
    session.add(Contact(name="Sarah Lee", details=json.dumps([{"kind": "phone", "value": "0412 555 019"}, {"kind": "email", "value": "sarah@example.com"}]), description="Landlord"))
    session.add(Contact(name="Tom Fox", details=json.dumps([{"kind": "phone", "value": "0412 555 020"}])))
    session.add(Reminder(text="Pay rent", due_at=datetime(2026, 12, 20, 9, 0)))
    session.commit()


@pytest.mark.parametrize("sentence", ["what are my notes missing", "what's missing from my notes", "what is missing in my notes?", "whats missing from my notebook"])
def test_what_notes_are_missing(client, gaps, sentence):
    line = said(client, sentence)
    assert "no category" in line and "Loose" in line and "Half" in line and "no tag" in line, line
    assert "Secret" not in line and "Filed" not in line, line


@pytest.mark.parametrize("sentence", ["what is incomplete", "what have i left unfinished", "whats unfinished", "what's still incomplete in my notebook"])
def test_what_is_unfinished_is_everything_open(client, gaps, goals, sentence):
    line = said(client, sentence)
    assert "Jobs" in line and "2 tasks" in line, line
    assert "Learn Spanish" in line and "Pay rent" in line and "Shell" in line, line


def test_which_notes_are_incomplete_is_of_notes(client, gaps, goals):
    line = said(client, "which notes are incomplete")
    assert "Jobs" in line and "Shell" in line and "Learn Spanish" not in line and "Pay rent" not in line, line


def test_contacts_have_gaps_too(client, gaps):
    line = said(client, "what is missing from my contacts")
    assert "no email" in line and "Tom Fox" in line, line


def test_nothing_missing_is_said(client, session):
    note(session, "Filed", 12, (2026, 12, 1), tags=["home"], category="Home")
    assert "nothing" in said(client, "what are my notes missing").lower()


@pytest.mark.parametrize(("sentence", "first"), [
    ("who do i have more details for", "Sarah Lee"), ("who do i have the most details about", "Sarah Lee"), ("which contact do i have the most info on", "Sarah Lee"),
    ("who do i have the least details for", "Tom Fox"), ("who do i have more details for, tom or sarah", "Sarah Lee"),
])
def test_who_is_known_best(client, gaps, sentence, first):
    line = said(client, sentence)
    assert first in line.split("\n")[0], line
    assert "phone" in line


@pytest.mark.parametrize(("sentence", "first"), [("longest title", "A much longer title than any other"), ("which note has the longest title", "A much longer title than any other"),
                                                  ("what's my longest note title", "A much longer title than any other"), ("shortest title", "Ox"), ("which note has the shortest title?", "Ox")])
def test_titles_by_their_length(client, session, sentence, first):
    note(session, "A much longer title than any other", 3, (2026, 12, 1))
    note(session, "Ox", 90, (2026, 12, 2))
    note(session, "Middling", 9, (2026, 12, 3))
    line = said(client, sentence)
    assert first in line.split("\n")[0] and f"{len(first)} characters" in line, line


@pytest.mark.parametrize(("sentence", "n"), [("3 random notes", 3), ("show me 3 random notes", 3), ("give me three random notes", 3), ("pick 2 notes at random", 2), ("a random note about gym", 1), ("5 random notes about gym", 4), ("some random notes", 3)])
def test_as_many_at_random_as_were_asked_for(client, session, sentence, n):
    for k in range(4):
        note(session, f"Gym {k}", 5, (2026, 12, 1 + k), tags=["gym"])
        if "gym" not in sentence:
            note(session, f"Other {k}", 5, (2026, 11, 1 + k))
    line = said(client, sentence)
    linked = re.findall(r"\(#/notes/(\d+)\)", line)
    assert len(linked) == len(set(linked)) == n, line
    assert "random" in line


@pytest.mark.parametrize("sentence", ["what is missing from the fridge", "how do solar and gas compare", "who has more details about the trip", "what is the longest river", "write three random words"])
def test_what_is_not_of_the_notebook_is_left_alone(client, gaps, sentence):
    line, _ = ask(client, sentence)
    assert "no category" not in line and "contacts" not in line and "characters" not in line


def test_each_month_in_the_trend_table_is_the_count_in_the_notebook(client, session, growing):
    from collections import Counter

    from tessellate.core.database import Entry

    made = Counter(e.created_at.strftime("%B %Y") for e in session.query(Entry))
    rows = dict(re.findall(r"\| (\w+ 20\d\d)(?: so far| \(so far\))? \| (\d+) \|", said(client, "am i writing more or less each month")))
    assert len(rows) >= 5
    assert {m: int(n) for m, n in rows.items()} == {m: made[m] for m in rows}
