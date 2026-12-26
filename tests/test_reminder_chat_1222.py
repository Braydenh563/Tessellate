"""Reminders said in Chat (audits a1, b2 and c1, 2026-12-22), end to end through `/chat/stream` and
`/chat/command/run`, with a model and with none: two reminders in one sentence are both set, a repeat no
word of three can hold is kept, and a reminder already set is moved, found and asked about by its name.

Fixed clock: Tuesday 22 December 2026, 08:00."""

from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo

import pytest
from sqlalchemy import select

from tessellate.core.database import Reminder
from tests._clock import pin_clock
from tests.test_chat_quiz_route_l283 import _chat

NOW = datetime(2026, 12, 22, 8, 0)
RENT, DENTIST = datetime(2026, 12, 28, 9, 0), datetime(2027, 1, 14, 9, 15)


@pytest.fixture(params=["none", "model"])
def page(request, session, monkeypatch):
    if request.param == "model":
        request.getfixturevalue("fake_ollama")
        request.getfixturevalue("fake_embeddings")
        client = request.getfixturevalue("ai_client")
    else:
        client = request.getfixturevalue("client")
    pin_clock(monkeypatch, NOW)
    session.add_all([
        Reminder(text="Pay the rent", due_at=RENT, created_at=NOW), Reminder(text="Dentist check-up", due_at=DENTIST, created_at=NOW),
        Reminder(text="Book the MOT", due_at=datetime(2026, 12, 21, 9, 0), done=True, created_at=NOW),
    ])
    session.commit()
    return client


def _confirm(client, question: str) -> dict:
    """The turn, and its card confirmed when it has one."""
    events = _chat(client, question)
    for card in events.get("act", []):
        ran = client.post("/chat/command/run", json={"label": card["label"], "steps": card["steps"]})
        assert ran.status_code == 200, ran.text
    return events


def _held(session) -> dict[str, list]:
    session.expire_all()
    out: dict[str, list] = {}
    for row in session.scalars(select(Reminder).where(Reminder.deleted_at.is_(None)).order_by(Reminder.due_at)):
        out.setdefault(row.text, []).append((row.due_at.replace(tzinfo=None), row.recurring))
    return out


@pytest.mark.parametrize(("said", "wanted"), [
    ("remind me to call mum tomorrow and to email Priya on friday",
     {"Call mum": [(datetime(2026, 12, 23, 9), "none")], "Email Priya": [(datetime(2026, 12, 25, 9), "none")]}),
    ("remind me to call mum tomorrow and pay the bill on friday",
     {"Call mum": [(datetime(2026, 12, 23, 9), "none")], "Pay the bill": [(datetime(2026, 12, 25, 9), "none")]}),
    ("remind me tomorrow to call mum and on friday to pay the bill",
     {"Call mum": [(datetime(2026, 12, 23, 9), "none")], "Pay the bill": [(datetime(2026, 12, 25, 9), "none")]}),
    ("remind me to take the pills tomorrow at 9 and again at 5",
     {"Take the pills": [(datetime(2026, 12, 23, 9), "none"), (datetime(2026, 12, 23, 17), "none")]}),
    ("remind me to stretch every weekday at 7am", {"Stretch": [(datetime(2026, 12, 23, 7), "FREQ=WEEKLY;BYDAY=MO,TU,WE,TH,FR")]}),
    ("wake me at 6", {"Wake up": [(datetime(2026, 12, 23, 6), "none")]}),
    ("nudge me tomorrow about the passport", {"The passport": [(datetime(2026, 12, 23, 9), "none")]}),
])
def test_what_chat_sets_is_what_was_said(page, session, said, wanted):
    _confirm(page, said)
    held = _held(session)
    assert {text: held.get(text) for text in wanted} == wanted


def test_the_card_names_both_times_before_anything_is_saved(page, session):
    events = _chat(page, "remind me to call mum tomorrow and pay the bill on friday")
    label = events["act"][0]["label"]
    assert "tomorrow" in label and "Friday" in label and len(events["act"][0]["steps"]) == 2
    assert "Call mum" not in _held(session)


def test_a_repeat_is_said_back(page):
    assert "every weekday" in _chat(page, "remind me to stretch every weekday at 7am")["act"][0]["label"]


@pytest.mark.parametrize("said", ["remind me to call mum on friday or saturday", "remind me to pay the card on the 5th and 20th", "remind me to stretch every hour"])
def test_what_cannot_be_told_is_asked(page, session, request, said):
    events = _confirm(page, said)
    assert "act" not in events
    if request.node.callspec.params["page"] == "none":  # a model asks in its own words
        assert "Which one" in events["text"] or "cannot repeat" in events["text"]
    assert len(_held(session)) == 3


@pytest.mark.parametrize(("said", "due"), [
    ("change the rent reminder to 10am", datetime(2026, 12, 28, 10)),
    ("move the rent reminder to 5.30pm", datetime(2026, 12, 28, 17, 30)),
    ("change the rent reminder to thursday", datetime(2026, 12, 24, 9)),
    ("push the rent reminder back a day", datetime(2026, 12, 29, 9)),
    ("push the rent reminder back by 2 hours", datetime(2026, 12, 28, 11)),
    ("bring the rent reminder forward a day", datetime(2026, 12, 27, 9)),
    ("make the rent reminder a week later", datetime(2027, 1, 4, 9)),
    ("change the rent reminder to tomorrow at 10am", datetime(2026, 12, 23, 10)),
])
def test_a_reminder_named_is_moved_from_its_own_time(page, session, said, due):
    _confirm(page, said)
    assert _held(session)["Pay the rent"] == [(due, "none")]


def test_the_times_are_said_on_the_persons_own_clock(client, session, monkeypatch):
    """A reminder is stored in UTC: at UTC+10 "when is it" said 11pm the day before."""
    from tessellate.core import deps

    zone = ZoneInfo("Australia/Brisbane")
    deps.get_config().set_preference("timezone", "Australia/Brisbane")
    pin_clock(monkeypatch, NOW.replace(tzinfo=zone))
    session.add(Reminder(text="Pay the rent", due_at=RENT.replace(tzinfo=zone), created_at=NOW.replace(tzinfo=zone)))
    session.commit()
    assert "Monday 28 December at 9am" in _chat(client, "when is the rent reminder")["text"]
    assert "Monday 28 December at 9am" in _chat(client, "what reminders do I have")["text"]
    assert "from Monday at 9am to Monday at 10am" in _chat(client, "change the rent reminder to 10am")["act"][0]["label"]
    assert "already have" in _chat(client, "remind me to pay the rent on 28 december at 9am")["text"].lower()


def test_a_reminders_time_is_not_the_busiest_hour():
    from tessellate.ai import notebook_stats

    assert not any(rule(q) and answer is notebook_stats._busiest for q in ("what time is my rent reminder", "what day is the rent reminder") for rule, answer in notebook_stats._LATER_RULES)


@pytest.mark.parametrize(("asked", "says"), [
    ("when is the dentist reminder", ("Dentist check-up", "14 January", "9:15")),
    ("what time is my rent reminder?", ("Pay the rent", "28 December")),
    ("when is my reminder to pay the rent", ("Pay the rent", "28 December")),
    ("did I set a reminder for the dentist", ("Yes", "Dentist check-up", "14 January")),
    ("do I have a reminder about the rent?", ("Yes", "Pay the rent")),
    ("did I set a reminder for the boiler", ("No, there is no reminder about boiler",)),
    ("when is the MOT reminder", ("Book the MOT", "ticked off")),
])
@pytest.mark.parametrize("page", ["none"], indirect=True)  # with a model the same line is its facts (`chat_extra.reminder_events`)
def test_a_reminder_is_asked_about_by_name(page, asked, says):
    text = _chat(page, asked)["text"]
    assert all(part in text for part in says), text


def test_a_day_back_keeps_the_clock_time_however_the_now_is_read(monkeypatch):
    """A real "now" carries microseconds, and 9am was moved to 8:59am the next day (audit 1222)."""
    from tessellate.ai import task_times

    monkeypatch.setattr(task_times, "own_wall", lambda due: due)
    now = NOW.replace(microsecond=1274)
    read = datetime(2026, 12, 23, 8, 0)  # "in a day", read to the second
    assert task_times.own_time(datetime(2026, 12, 28, 9), read, {"by": 1}, now) == datetime(2026, 12, 29, 9)
    assert task_times.own_time(datetime(2026, 12, 28, 9), read, {"by": -1}, now) == datetime(2026, 12, 27, 9)
