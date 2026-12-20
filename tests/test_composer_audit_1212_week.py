"""Composer audit 2026-12-12 row 15 (L-chat-484), the rest: "this week" was
Mon 7 to Sun 13 in the count, "the last seven days" in the review and Sat 12
to Fri 18 in what is due, and "what reminders do I have" said "You have one
due today, two overdue." over three of seven reminders.

An answer that says "this week" now means the one week (Monday to Sunday,
`recognise_windows.week_bounds`); the weekend's look ahead (C50) is said as
"the next seven days", and a review on a Monday as "the last seven days". The
reminder list opens on the total the count gives. Read aloud in each
assertion. Fixed clock: Saturday 12 December 2026."""

from __future__ import annotations

from datetime import date

from tessellate.ai import review_digest
from tests._clock import pin_clock
from tests._seed_composer_1212 import NOW, seed, seed_reminders
from tests.test_chat_quiz_route_l283 import _chat


def test_the_review_and_the_count_read_one_week(client, session, monkeypatch):
    pin_clock(monkeypatch, NOW)
    seed(session)
    review = _chat(client, "review my week")["text"]
    #: Read aloud: "You wrote four notes this week, from 8 December to today. ..."
    #: L-chat-485 put what the week held first, so the count is the second paragraph.
    assert review.split("\n\n")[1].startswith("You wrote four notes this week, from 8 December to today."), review
    happened = _chat(client, "what happened this week")["text"]
    #: Read aloud: "This week (7 to 12 December) you made four notes: ..."
    assert happened.startswith("This week (7 to 12 December) you made four notes"), happened
    #: Read aloud: "You have written 4 notes this week."
    assert _chat(client, "how many notes did I write this week")["text"] == "You have written 4 notes this week."


def test_the_days_ahead_from_a_saturday_are_not_called_this_week(client, session, monkeypatch):
    pin_clock(monkeypatch, NOW)
    seed(session)
    said = _chat(client, "what is due this week")["text"]
    #: Read aloud: "Coming up, the next seven days (Sat 12 Dec to Fri 18 Dec): one dated item." then the dentist (the head is the seed's pick, which holds the hour, L-chat-774).
    assert said.startswith("Coming up, the next seven days (Sat 12 Dec to Fri 18 Dec): one dated item."), said


def test_a_review_on_a_monday_says_the_last_seven_days():
    assert review_digest.week_window(date(2026, 12, 7)) == (date(2026, 12, 1), "in the last seven days")
    assert review_digest.week_window(date(2026, 12, 12)) == (date(2026, 12, 7), "this week")


def test_the_reminder_list_and_the_count_say_one_number(client, session, monkeypatch):
    pin_clock(monkeypatch, NOW)
    seed(session)
    seed_reminders(session)
    listed = _chat(client, "what reminders do I have")["text"]
    #: Read aloud: "You have seven open reminders: one due today, two overdue and four later." then seven lines.
    assert listed.startswith("You have seven open reminders: one due today, two overdue and four later."), listed
    assert listed.count("\n- ") == 7, listed
    counted = _chat(client, "how many reminders do I have")["text"]
    #: Read aloud: "You have 7 open reminders, 2 of them overdue."
    assert counted.startswith("You have 7 open reminders"), counted
    today = _chat(client, "do I have any reminders today")["text"]
    #: A day named keeps that day's list: "You have one due today, two overdue."
    assert today.startswith("You have one due today, two overdue."), today
