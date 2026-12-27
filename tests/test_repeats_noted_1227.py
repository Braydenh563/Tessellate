"""What a note says comes round again is offered as the repeating reminder it is (free roam, 2026-12-27).

"Rent is due on the 1st of every month" names no one day, so no page but Capture's chip ever spoke of it: the reminder
box read the words, and the Reminders page listed only the days notes name. The suite's clock is Saturday 1 August
2026, noon.
"""

from __future__ import annotations

import pytest

from tests._clock import SUITE_NOW, pin_clock


@pytest.fixture(autouse=True)
def _clock(monkeypatch):
    pin_clock(monkeypatch, SUITE_NOW)


def _write(client, content: str, **more) -> int:
    answer = client.post("/entries", json={"content": content, **more})
    assert answer.status_code == 201, answer.text
    return answer.json()["id"]


def _noted(client) -> list[dict]:
    return client.get("/reminders/noted?limit=50").json()["dates"]


@pytest.mark.parametrize(("line", "text", "on", "repeats", "recurring"), [
    ("Rent is due on the 1st of every month", "Rent is due", "2026-09-01", "every month on the 1st", "monthly"),
    ("- [ ] Bins go out every Tuesday", "Bins go out", "2026-08-04", "every Tuesday", "weekly"),
    ("Swimming, Tuesdays and Thursdays 6pm", "Swimming", "2026-08-04", "every Tuesday and Thursday", "FREQ=WEEKLY;BYDAY=TU,TH"),
    ("Renew the car insurance every year on 12 March", "Renew the car insurance", "2027-03-12", "every year", "FREQ=YEARLY"),
    ("I need to water the ferns every other Sunday", "Water the ferns", "2026-08-02", "every other Sunday", "FREQ=WEEKLY;INTERVAL=2;BYDAY=SU"),
    ("Take the tablets every day at 8am", "Take the tablets", "2026-08-02", "every day", "daily"),
])
def test_a_repeat_a_note_states_is_offered_once_as_that_repeat(client, line, text, on, repeats, recurring):
    note = _write(client, line)
    [found] = _noted(client)
    assert (found["text"], found["on"], found["repeats"], found["remind"]["recurring"], found["entry_id"]) == (text, on, repeats, recurring, note)
    made = client.post("/reminders", json=found["remind"])
    assert made.status_code == 201, made.text
    assert _noted(client) == []


@pytest.mark.parametrize("line", [
    "I run every morning at 7", "Mum rings every Sunday", "The cafe is closed on Mondays", "We used to meet every Friday",
    "Take vitamin D daily", "Every time it rains the roof leaks", "Do the bins go out every Tuesday?", "- [x] Bins go out every Tuesday",
    "The bus comes every 10 minutes", "They argued every Friday last year",
])
def test_a_habit_a_fact_or_what_is_over_is_not_a_plan(client, line):
    _write(client, line)
    assert _noted(client) == []


def test_not_this_one_is_of_the_words_and_undone_whole(client):
    _write(client, "Bins go out every Tuesday")
    _write(client, "Bins go out every Tuesday")
    [found] = _noted(client)
    client.post("/reminders/noted/not-now", json={"key": found["key"]})
    assert _noted(client) == []
    client.post("/reminders/noted/not-now", json={"key": found["key"], "undo": True})
    assert [d["text"] for d in _noted(client)] == ["Bins go out"]


def test_an_archived_note_and_the_dashboards_week_leave_it_out(client):
    note = _write(client, "Bins go out every Tuesday")
    assert client.get("/reminders/noted?repeats=false").json() == {"dates": [], "total": 0}
    client.post(f"/entries/{note}/archive")
    assert _noted(client) == []


def test_one_already_ringing_from_elsewhere_is_not_offered(client):
    client.post("/reminders", json={"text": "Bins go out", "due_at": "2026-08-04T09:00:00+00:00", "recurring": "weekly"})
    _write(client, "Bins go out every Tuesday")
    assert _noted(client) == []


def test_repeats_stand_among_the_days_soonest_first(client):
    _write(client, "Dentist on 3 August at 10am")
    _write(client, "Bins go out every Tuesday")
    _write(client, "Mum's birthday is 14 October")
    assert [(d["text"], d["on"], d["repeats"]) for d in _noted(client)] == [
        ("Dentist", "2026-08-03", ""), ("Bins go out", "2026-08-04", "every Tuesday"), ("Mum's birthday", "2026-10-14", "every year")]


@pytest.mark.parametrize("line", ["Team standup every Monday at 9am", "Rent is due on the 1st of every month"])
def test_one_ticked_and_gone_to_its_next_turn_is_not_offered_for_the_one_just_done(client, line):
    """Blind test, 2026-12-27: its weekday was read as a day of its own once the reminder had rolled past it."""
    _write(client, line)
    made = client.post("/reminders", json=_noted(client)[0]["remind"]).json()
    client.post(f"/reminders/{made['id']}/complete")
    assert _noted(client) == []
