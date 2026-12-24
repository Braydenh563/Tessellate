"""The Statistics page the owner asked for on 2026-12-24: the year's days and the categories' shares are always there, and
the ask box can be worded by the model, from the page's own counts and never a number of its own."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

import pytest

from tessellate.ai import stats_ask, stats_model, stats_page, stats_period
from tessellate.core import deps
from tessellate.core.database import Category, Entry

NOW = datetime(2026, 10, 14, 15, 0, tzinfo=timezone.utc)


@pytest.fixture
def written(client):
    with deps.get_db().session() as session:
        home, work = Category(name="Home"), Category(name="Work")
        session.add_all([home, work])
        session.flush()
        for back in (0, 1, 2, 3, 40, 200, 300):
            filed = (home if back < 2 else work).id
            session.add(Entry(content="one two three", tags=json.dumps(["idea"]), category_id=filed, created_at=NOW - timedelta(days=back)))
        session.commit()
        yield session


def _section(session, period: str, key: str = "overview") -> dict:
    page = stats_page.page(session, NOW, stats_period.named(period, NOW.date()))
    return next(one for one in page["sections"] if one["key"] == key)


@pytest.mark.parametrize("period", ["week", "month", "year", "all"])
def test_the_days_grid_is_on_every_period(written, period):
    heat = next(chart for chart in _section(written, period)["charts"] if "counts" in chart)
    #: A week or a month is shown in the year that ends with it, so all but the oldest notes are squares.
    assert len(heat["counts"]) > 280 and sum(heat["counts"]) == 7


def test_the_shares_add_up_to_the_notes_counted(written):
    shares = next(chart for chart in _section(written, "week")["charts"] if chart.get("share"))
    assert sum(row["value"] for row in shares["rows"]) == shares["whole"] == 3
    assert {row["label"] for row in shares["rows"]} == {"Home", "Work"}


def test_a_hello_is_answered_as_one_and_the_unread_gets_questions_to_press(client, written):
    assert stats_ask.ask("hello", written, NOW, {}).kind == "social"
    assert "not understood" not in stats_ask.ask("thanks", written, NOW, {}).text
    unread = client.post("/statistics/ask", json={"question": "what is the capital of France"}).json()
    assert unread["kind"] == "none" and unread["next"]


class _Models:
    def utility_model(self) -> str:
        return "small"


class _Says:
    def __init__(self, text: str, running: bool = True):
        self.text, self.running, self.sent = text, running, []

    def is_running(self) -> bool:
        return self.running

    def chat(self, model, messages, mode=None):
        self.sent.append(messages)
        return {"content": self.text}


def _said(session, reply: _Says):
    counted = stats_ask.ask("how many notes this week", session, NOW, {})
    page = stats_page.page(session, NOW, stats_period.named("week", NOW.date()))
    return counted, stats_model.say("how many notes this week", counted, page, _Models(), reply)


def test_the_model_words_the_counts_it_was_given(written):
    reply = _Says("You wrote 3 notes this week, most of them at home.")
    counted, said = _said(written, reply)
    assert (said.by, said.text, said.note) == ("model", reply.text, "")
    assert counted.text in reply.sent[0][1]["content"]


def test_a_number_the_model_made_up_is_not_shown(written):
    counted, said = _said(written, _Says("You wrote 57 notes this week."))
    assert said.by == "composer" and said.text == counted.text and said.note == stats_model.GUESSED


def test_no_model_says_so_and_still_answers(client, written):
    counted, said = _said(written, _Says("", running=False))
    assert said.by == "composer" and said.text == counted.text and said.note == stats_model.NO_MODEL
    body = client.post("/statistics/ask", json={"question": "how many notes do I have", "by": "ai", "period": "week"}).json()
    assert body["by"] == "composer" and "7 notes" in body["text"] and body["note"]
