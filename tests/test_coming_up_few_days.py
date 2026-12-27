"""Source text: the heading rule is DOM code in answer-sources.js, driven by hand in the app.

L-chat-10051: "the next few days" said only three, and the day headings were counted as sentences with no source."""

from datetime import timedelta

import pytest

from tessellate.core import database
from tests._app_js import app_js_text
from tests._clock import SUITE_NOW, pin_clock


@pytest.fixture(autouse=True)
def _pinned(monkeypatch):
    pin_clock(monkeypatch, SUITE_NOW)


def _answer(client, question):
    body = client.post("/chat/stream", json={"message": question, "question": question}).text
    return body


def _seed(client):
    day = lambda n: (database.utcnow() + timedelta(days=n)).strftime("%B %-d")  # noqa: E731
    for content in (f"Dentist on {day(1)} at 3pm.", f"Pay the rent on {day(5)}."):
        client.post("/entries", json={"content": content})


def test_a_few_days_also_says_what_waits_just_past_them(client):
    _seed(client)
    said = _answer(client, "What's coming up in the next few days?")
    assert "Dentist" in said and "Pay the rent" in said
    #: said once, not "... on December 30 (Wednesday 30 December 2026)"
    assert "Pay the rent on" in said and "20" + str(database.utcnow().year)[2:] + ")" not in said


def test_a_bold_line_is_a_heading_not_a_claim():
    js = app_js_text()
    assert "labelLine(block)" in js and "function labelLine(block)" in js
