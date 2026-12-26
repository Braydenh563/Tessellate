"""L-general-7600, 7601: a repeat ends at a season or a year, leaves single dates out, and the country once named is kept."""

from datetime import datetime

import pytest

from tessellate.ai import recognise_reminders as reminders
from tessellate.ai import recognise_windows
from tessellate.ai.recognise_repeats import rule_words

NOW = datetime(2026, 12, 22, 8, 0)


@pytest.fixture(autouse=True)
def _australia(monkeypatch):
    monkeypatch.setitem(recognise_windows._HEMISPHERE, "reported", "en-AU")  # noqa: SLF001


@pytest.mark.parametrize("said, last", [
    ("water weekly until summer", "20271130"),
    ("water weekly until autumn", "20270228"),
    ("water weekly through autumn", "20270531"),
    ("gym every monday until 2028", "20271231"),
    ("gym every monday through 2027", "20271231"),
    ("gym every monday until the end of 2027", "20271231"),
])
def test_ends_at_a_season_or_a_year(said, last):
    read = reminders.parse_reminder_text(said, NOW)
    assert not read.get("ask"), read
    assert read["recurring"].endswith(f"UNTIL={last}"), read["recurring"]


@pytest.mark.parametrize("said, part, words", [
    ("call every friday except 25 december", "NOTON=1225", "except on 25 December"),
    ("call every day except december 25 and 1 january", "NOTON=1225,0101", "except on 25 December and 1 January"),
    ("call every day except on the 25th of december 2026", "NOTON=20261225", "except on 25 December 2026"),
])
def test_one_date_is_left_out(said, part, words):
    read = reminders.parse_reminder_text(said, NOW)
    assert not read.get("ask"), read
    assert read["text"] == "Call" and part in read["recurring"] and reminders.STORED_RULE.fullmatch(read["recurring"])
    assert rule_words(read["recurring"]).endswith(words)
    at = read["due_at"]
    for _ in range(5):
        assert f"{at:%m%d}" != "1225", read["recurring"]
        at = reminders.next_occurrence(read["recurring"], at)


@pytest.mark.parametrize("said", ["swim every friday except school holidays", "swim every friday during term time"])
def test_term_time_is_asked_for_in_words(said):
    assert "School term and holiday dates are not known here" in reminders.parse_reminder_text(said, NOW)["ask"]


def test_the_date_is_in_the_calendar_file(client):
    made = client.post("/reminders", json={"text": "Call", "due_at": "2090-12-18T09:00:00Z", "recurring": "FREQ=WEEKLY;BYDAY=MO;NOTON=1225"})
    assert made.status_code in (200, 201), made.text
    text = client.get(f"/reminders/{made.json()['id']}/export.ics").text.replace("\r\n ", "")
    theirs = "\n".join(line for line in text.split("\r\n") if not line.startswith("X-TESSELLATE"))  # what another calendar reads
    assert "NOTON" not in theirs and "EXDATE" in text and "20901225T" in text


def test_the_country_named_once_is_kept(client, monkeypatch):
    from tessellate.ai import recognise_holidays
    from tessellate.core import deps

    monkeypatch.setitem(recognise_windows._HEMISPHERE, "reported", "en")  # noqa: SLF001
    monkeypatch.setitem(recognise_holidays._SAVED_REGION, "value", "")  # noqa: SLF001
    said = "standup every weekday except bank holidays"
    assert "Which country" in reminders.parse_reminder_text(said, NOW)["ask"]
    read = reminders.parse_reminder_text(f"{said} in Australia", NOW)
    client.post("/reminders", json={"text": "Standup", "due_at": "2090-12-22T09:00:00Z", "recurring": read["recurring"]})
    assert deps.get_config().get_preference("holiday_region", "") == "AU"
    assert not reminders.parse_reminder_text(said, NOW).get("ask")
    cleared = client.put("/preferences", json={"holiday_region": "AU"})
    assert cleared.status_code == 200
