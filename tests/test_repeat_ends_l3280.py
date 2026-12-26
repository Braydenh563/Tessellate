"""L-general-3280: a repeat with an end (a day, a length, a count) is kept as the rule's UNTIL, and stops there."""

from datetime import date, datetime

import pytest

from tessellate.ai import recognise_reminders as reminders
from tessellate.ai.recognise_repeats import rule_words

NOW = datetime(2026, 12, 22, 8, 0)  # a Tuesday

@pytest.mark.parametrize("said, rule", [
    ("take bins out every friday for 4 weeks", "FREQ=WEEKLY;UNTIL=20270121"),
    ("take pills every day for a week at 9am", "FREQ=DAILY;UNTIL=20261228"),
    ("take pills every day for the next 10 days at 9am", "FREQ=DAILY;UNTIL=20261231"),
    ("call Sam every friday 5 times", "FREQ=WEEKLY;UNTIL=20270122"),
    ("take bins out every friday until 1 march", "FREQ=WEEKLY;UNTIL=20270301"),
    ("standup every weekday until 1 march at 7am", "FREQ=WEEKLY;BYDAY=MO,TU,WE,TH,FR;UNTIL=20270301"),
    ("take bins out every friday from 4 january to 1 march", "FREQ=WEEKLY;UNTIL=20270301"),
])
def test_an_end_is_kept(said, rule):
    read = reminders.parse_reminder_text(said, NOW)
    assert not read.get("ask") and read["recurring"] == rule and reminders.STORED_RULE.fullmatch(rule)
    assert not {"until", "times", "for"} & set(read["text"].lower().split())

@pytest.mark.parametrize("said", [
    "take bins out weekly until march",
    "take pills every day for a few days",
    "take bins out every friday except bank holidays",
    "standup every weekday until 1 march except 25 december",
])
def test_what_cannot_be_kept_is_still_asked(said):
    assert reminders.parse_reminder_text(said, NOW)["ask"]

def test_the_rule_is_said_and_stops():
    rule = "FREQ=WEEKLY;UNTIL=20270301"
    assert rule_words(rule) == "every week until 1 March 2027"
    assert not reminders.past_end(rule, date(2027, 3, 1))
    assert reminders.past_end(rule, date(2027, 3, 5))
    assert not reminders.past_end("weekly", date(2090, 1, 1))

def test_ticking_the_last_one_finishes_it(client):
    made = client.post("/reminders", json={"text": "Bins", "due_at": "2090-01-06T09:00:00Z", "recurring": "FREQ=WEEKLY;UNTIL=20900108"})
    assert made.status_code in (200, 201), made.text
    done = client.put(f"/reminders/{made.json()['id']}", json={"done": True})
    assert done.status_code == 200 and done.json()["done"] is True
    #: A repeat leaves at clock times with no zone, so its end is written the same way (RFC 5545 3.3.10).
    assert "UNTIL=20900108T235959\r\n" in client.get(f"/reminders/{made.json()['id']}/export.ics").text
