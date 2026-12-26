"""Lane DT (owner screenshot, model off): "stuff done today" was asked back as
"has me stumped" with "Sources: 1 note" under it. Informal "what did I do"
phrasings read as the day's activity, goals and ticked steps are part of it,
an empty day says so with the nearest day, and a stumped line carries no
sources and pairs its quote marks. Fixed clock throughout."""

from __future__ import annotations

from datetime import date, datetime, timedelta

import pytest

import tests._seed_r9_1109 as sd
from tessellate.ai import activity, composer_unplaced
from tessellate.core.database import Goal, GoalItem

TODAY = date(2026, 12, 13)

#: Each says "what did I do <window>" in other words (the owner's, then its kin).
INFORMAL = {
    "stuff done today": "today",
    "stuff done today?": "today",
    "things I did today": "today",
    "things I did today?": "today",
    "what I got done today": "today",
    "what I got done today?": "today",
    "work done yesterday": "yesterday",
    "work done yesterday?": "yesterday",
    "stuff done this week": "this week",
    "everything I did yesterday": "yesterday",
}


@pytest.mark.parametrize("question", sorted(INFORMAL))
def test_informal_phrasings_read_as_every_kind_of_activity(question):
    asked = activity.read(question, TODAY)
    plain = activity.read(f"what did I do {INFORMAL[question]}", TODAY)
    assert asked is not None, question
    assert (asked.start, asked.end, asked.verb, asked.kinds) == (plain.start, plain.end, "all", frozenset()), asked


@pytest.mark.parametrize("question", ["what did I do at work today", "what did I write about work today", "work today", "stuff"])
def test_a_subject_or_no_doing_is_not_read_as_activity(question):
    assert activity.read(question, TODAY) is None


def test_a_finish_word_still_reads_ticked_off_things_only():
    asked = activity.read("what did I finish today", TODAY)
    assert asked.verb == "done" and {"reminder", "goal"} <= asked.kinds


def _goal(session, at: datetime):
    goal = Goal(title="Run a 10k", kind="goal", created_at=at - timedelta(days=20), done_at=at)
    session.add(goal)
    session.flush()
    session.add(GoalItem(goal_id=goal.id, text="Book the race", done_at=at - timedelta(hours=1), created_at=at - timedelta(days=20)))
    session.commit()


def _ask(client, monkeypatch, question):
    sd.fix_clock(monkeypatch)
    return sd.ask(client, question, notes_only=False)


def _seed_today(session):
    sd.seed(session)
    note = sd.manager.create_entry(session, "# Standup\n\nShipped the login fix and wrote the release notes.", category_name="Uncategorised")
    note.created_at = note.updated_at = sd.NOW.replace(hour=9)
    session.commit()


@pytest.mark.parametrize("question", ["stuff done today", "things I did today?", "what I got done today"])
def test_chat_answers_informal_phrasings_as_what_did_i_do(client, session, monkeypatch, question):
    _seed_today(session)
    _goal(session, sd.NOW.replace(hour=8))
    said = _ask(client, monkeypatch, question)["text"]
    plain = _ask(client, monkeypatch, "what did I do today")["text"]
    assert said == plain, (said, plain)
    assert "Standup" in said and "Run a 10k" in said and "Book the race" in said, said
    assert "stumped" not in said and "catch" not in said


def test_yesterday_informal_matches_the_plain_question(client, session, monkeypatch):
    sd.seed(session)
    said = _ask(client, monkeypatch, "work done yesterday")["text"]
    assert said == _ask(client, monkeypatch, "what did I do yesterday")["text"], said


def test_an_empty_day_says_so_and_names_the_nearest_day(client, session, monkeypatch):
    sd.seed(session)  # nothing on 9 November; the newest note is a day older
    out = _ask(client, monkeypatch, "stuff done today")
    said = out["text"]
    assert said.startswith("Nothing was "), said
    assert "today" in said and "8 November" in said, said
    asks = [a for e in out["events"] if e.get("type") == "offer" for a in e["offer"].get("asks", [])]
    assert any("8 November" in a for a in asks), asks


def test_reaching_a_goal_is_said_as_reached(session):
    _goal(session, datetime(2026, 12, 13, 8, 0))
    from zoneinfo import ZoneInfo

    out = activity.answer("what did I do today", session, now=datetime(2026, 12, 13, 12, 0, tzinfo=ZoneInfo("UTC")))
    assert "- Reached the goal **Run a 10k**." in out.text, out.text
    assert "- Ticked off the step Book the race (Run a 10k)." in out.text, out.text


@pytest.mark.parametrize("web_on", [True, False])
@pytest.mark.parametrize("message", ["stuff done today", "yeet?", "“quoted” already", 'say "hi"'])
def test_the_stumped_line_pairs_its_quote_marks(message, web_on):
    for seed in range(12):
        line = composer_unplaced.clarify(message, web_on=web_on, seed=str(seed))
        opens, closes = line.find("“"), line.find("”")
        assert line.count("“") == line.count("”") == 1, line
        assert 0 <= opens < closes, line


def test_the_stumped_line_quotes_the_words_without_the_question_mark():
    assert "“yeet”" in composer_unplaced.clarify("yeet?", web_on=True, seed="1")


def test_a_stumped_line_carries_no_sources(client, session, monkeypatch):
    """A message nothing placed, asked after a date search found a note: the
    last meta has no rows, so no "Sources: 1 note" sits under the question."""
    sd.seed(session)
    out = _ask(client, monkeypatch, "yeet yesterday")
    assert "yeet" in out["text"] and "?" in out["text"], out["text"]
    metas = [e for e in out["events"] if e.get("type") == "meta"]
    assert metas and metas[-1]["raw_results"] == [], metas[-1]
    assert not [e for e in out["events"] if e.get("type") == "grounding"]
