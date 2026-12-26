"""`POST /reminders/parse` and Quick add's reading, as the app calls them (the review of
2026-12-22, findings 3, 13 and 14): nothing past is saved, a date the other side of a clock
change keeps its clock, and two reminders in one sentence are both offered."""

from __future__ import annotations

from datetime import datetime

import pytest

from tests._clock import pin_clock

#: A Tuesday, on London's winter clock (UTC).
NOW = datetime(2026, 12, 22, 9, 0)


@pytest.fixture(autouse=True)
def _december(monkeypatch):
    pin_clock(monkeypatch, NOW)


def _parse(client, text, **body):
    return client.post("/reminders/parse", json={"text": text, "tz_offset_minutes": 0, **body})


@pytest.mark.parametrize("words", ["call Sam today at 5am", "call Sam on 1 January 2020", "call Sam on monday and tuesday", "gym weekly except school holidays"])
def test_a_question_saves_nothing(client, words):
    got = _parse(client, words)
    assert got.status_code == 422 and got.json()["detail"].endswith((".", "?"))
    assert client.get("/reminders").json() == []


def test_a_summer_date_said_in_winter_keeps_its_clock(client):
    saved = client.put("/preferences", json={"timezone": "Europe/London"})
    assert saved.status_code == 200
    assert _parse(client, "call Sam on 1 April at 9am").json()["due_at"].startswith("2027-04-01T08:00")
    assert _parse(client, "call Sam on 1 February at 9am").json()["due_at"].startswith("2027-02-01T09:00")
    offered = client.post("/reminders/suggest", json={"text": "I need to call Sam on 1 April at 9am", "tz_offset_minutes": 0}).json()
    assert offered["suggestion"]["due_at"].startswith("2027-04-01T08:00")


def test_a_browser_somewhere_else_is_believed_over_the_saved_zone(client):
    client.put("/preferences", json={"timezone": "Europe/London"})
    assert _parse(client, "call Sam tomorrow at 9am", tz_offset_minutes=600).json()["due_at"].startswith("2026-12-22T23:00")


def test_the_browsers_language_orders_a_numeric_date(client):
    assert _parse(client, "call Sam on 3/4/2027 at 9am", locale="en-US").json()["due_at"].startswith("2027-03-04")
    assert _parse(client, "call Sam on 3/4/2027 at 9am", locale="en-GB").json()["due_at"].startswith("2027-04-03")


def test_two_reminders_in_one_sentence_are_both_made(client):
    made = _parse(client, "call Sam tomorrow and email Jo on Friday at 3pm").json()
    assert (made["text"], made["due_at"][:16]) == ("Call Sam", "2026-12-23T09:00")
    assert (made["also"]["text"], made["also"]["due_at"][:16]) == ("Email Jo", "2026-12-25T15:00")
    assert len(client.get("/reminders").json()) == 2


def test_quick_add_names_both_before_it_saves(client):
    read = client.get("/read", params={"q": "call Sam tomorrow at 9am and email Jo on Friday at 3pm", "surface": "reminder", "now": "2026-12-22T09:00+00:00"}).json()
    assert read["slots"]["due_at"] is None
    said = (
        "That is two reminders: \u201cCall Sam\u201d on Wednesday 23 December at 09:00, "
        "and \u201cEmail Jo\u201d on Friday 25 December at 15:00."
    )
    # A field that can make both says so; a task box or a note's toast asks for one at a time.
    assert read["slots"]["both"] == f"{said} Add again to save both."
    assert read["question"] == f"{said} Add them one at a time."


def test_a_list_of_days_is_not_two_reminders(client):
    read = client.get("/read", params={"q": "call Sam on monday and tuesday at 9am", "surface": "reminder", "now": "2026-12-22T09:00+00:00"}).json()
    assert "both" not in read["slots"]
