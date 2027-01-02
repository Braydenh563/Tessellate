"""L-general-6351: a repeat that leaves days out, or ends at a month, is kept, said, rolled on and exported."""

from datetime import datetime

import pytest

from tessellate.ai import recognise_reminders as reminders
from tessellate.ai import recognise_windows
from tessellate.ai.recognise_repeats import rule_words

NOW = datetime(2026, 12, 22, 8, 0)  # a Tuesday


@pytest.fixture(autouse=True)
def _australia(monkeypatch):
    monkeypatch.setitem(recognise_windows._HEMISPHERE, "reported", "en-AU")  # noqa: SLF001


@pytest.mark.parametrize("said, rule, words, due", [
    ("gym on mondays not in august at 7am", "FREQ=WEEKLY;BYDAY=MO;BYMONTH=1,2,3,4,5,6,7,9,10,11,12", "every Monday except in August", "2026-12-28"),
    ("standup every weekday except bank holidays at 9am", "FREQ=WEEKLY;BYDAY=MO,TU,WE,TH,FR;HOLIDAYS=AU",
     "every weekday except public holidays", "2026-12-22"),
    ("pay card on the last working day of every month", "FREQ=MONTHLY;BYDAY=MO,TU,WE,TH,FR;BYSETPOS=-1;HOLIDAYS=AU",
     "every last working day of the month", "2026-12-31"),
    ("file it on the last weekday of the month", "FREQ=MONTHLY;BYDAY=MO,TU,WE,TH,FR;BYSETPOS=-1",
     "every last weekday of the month", "2026-12-31"),
    ("take bins out weekly until march", "FREQ=WEEKLY;UNTIL=20270228", "every week until 28 February 2027", "2026-12-22"),
    ("water every monday through march", "FREQ=WEEKLY;UNTIL=20270331", "every week until 31 March 2027", "2026-12-28"),
])
def test_kept_and_said(said, rule, words, due):
    read = reminders.parse_reminder_text(said, NOW)
    assert not read.get("ask"), read
    assert reminders.STORED_RULE.fullmatch(read["recurring"]) or read["recurring"] == "weekly"
    assert read["recurring"] == rule
    assert rule_words(read["recurring"]).endswith(words.split(" ", 1)[1])
    assert read["due_at"].date().isoformat() == due


def test_the_turns_skip():
    step = reminders.next_occurrence
    august = "FREQ=WEEKLY;BYMONTH=1,2,3,4,5,6,7,9,10,11,12"
    assert step(august, datetime(2027, 7, 26, 7)).date().isoformat() == "2027-09-06"
    # Christmas Day is passed over; with no state saved, only the national days are.
    weekdays = "FREQ=WEEKLY;BYDAY=MO,TU,WE,TH,FR;HOLIDAYS=AU"
    assert step(weekdays, datetime(2026, 12, 24, 9)).date().isoformat() == "2026-12-28"
    # The last working day of December 2027: the 31st is a Friday and no holiday; January 2027's last is the 29th.
    last = "FREQ=MONTHLY;BYDAY=MO,TU,WE,TH,FR;BYSETPOS=-1;HOLIDAYS=AU"
    assert step(last, datetime(2026, 12, 31, 9)).date().isoformat() == "2027-01-29"


def test_no_country_is_asked(monkeypatch):
    monkeypatch.setitem(recognise_windows._HEMISPHERE, "reported", "en")  # noqa: SLF001
    for said in ("standup every weekday except bank holidays", "pay card on the last working day of every month"):
        assert "Which country" in reminders.parse_reminder_text(said, NOW)["ask"]
    read = reminders.parse_reminder_text("standup every weekday except bank holidays in Australia", NOW)
    assert read["recurring"].endswith("HOLIDAYS=AU")


def test_stored_ticked_and_exported(client):
    rule = "FREQ=WEEKLY;BYDAY=MO,TU,WE,TH,FR;HOLIDAYS=AU"
    made = client.post("/reminders", json={"text": "Standup", "due_at": "2090-12-22T09:00:00Z", "recurring": rule})
    assert made.status_code in (200, 201), made.text
    assert made.json()["repeat_words"] == "every weekday except public holidays"
    text = client.get(f"/reminders/{made.json()['id']}/export.ics").text.replace("\r\n ", "")
    theirs = "\n".join(line for line in text.split("\r\n") if not line.startswith("X-TESSELLATE"))  # what another calendar reads
    assert "RRULE:FREQ=WEEKLY;BYDAY=MO,TU,WE,TH,FR\r\n" in text and "HOLIDAYS" not in theirs
    assert "EXDATE:" in text and "20901225T090000" in text


def test_the_chip_says_the_days_left_out():
    from tessellate.ai import reading

    got = reading.read("water plants every friday not in august", now=NOW, context={"surface": "reminder", "locale": "en-AU"})
    assert [s.read_as for s in got.spans if s.kind == "recurrence"] == ["every Friday except in August"]


@pytest.mark.parametrize("said", ["every year on 3 march except in march pay tax", "every 12 months except in december, pay"])
def test_a_repeat_whose_every_turn_is_left_out_is_asked_about(said):
    got = reminders.parse_reminder_text(said, datetime(2026, 12, 26, 10))
    assert got["due_at"] is None and got["recurring"] == "none" and "month" in got["ask"], got
