"""A day written again in a note moves the reminder made from it, and a job ticked in the note finishes the reminder
"In your notes" made of it, which is called without its day (`entry/task_follow.py`)."""

import pytest

from tests._clock import SUITE_NOW, pin_clock


@pytest.fixture(autouse=True)
def _suite_clock(monkeypatch):
    pin_clock(monkeypatch, SUITE_NOW)


def _note(client, content: str) -> int:
    return client.post("/entries", json={"content": content}).json()["id"]


def _offered(client, note: int, at: int = 0) -> dict:
    """The reminder one press on "In your notes" makes."""
    dates = [d for d in client.get("/reminders/noted?limit=50").json()["dates"] if d["entry_id"] == note]
    return client.post("/reminders", json=dates[at]["remind"]).json()


def _edit(client, note: int, old: str, new: str) -> dict:
    content = client.get(f"/entries/{note}").json()["content"]
    assert old in content
    return client.put(f"/entries/{note}", json={"content": content.replace(old, new)}).json()


def _now(client, made: dict) -> tuple[str, str, bool]:
    row = client.get(f"/reminders/{made['id']}").json()
    return row["text"], row["due_at"][:16], row["done"]


def test_a_new_day_in_the_line_moves_its_reminder_and_says_so(client):
    note = _note(client, "Dentist check-up on 12 August")
    made = _offered(client, note)
    saved = _edit(client, note, "12 August", "20 August")
    assert _now(client, made) == ("Dentist check-up", "2026-08-20T09:00", False)
    [time] = saved["reminder_times"]
    assert (time["id"], time["was"][:10], time["due_at"][:10]) == (made["id"], "2026-08-12", "2026-08-20")
    #: The new day has its reminder: it is not offered another.
    assert client.get("/reminders/noted").json()["total"] == 0


@pytest.mark.parametrize(("line", "old", "new", "due"), [
    ("- [ ] Buy bulbs by 12 August", "12 August", "20 August", "2026-08-20T09:00"),
    ("Dinner with Sam on 14 August at 7pm", "at 7pm", "at 8pm", "2026-08-14T20:00"),
    ("Dinner with Sam on 14 August at 7pm", "14 August", "15 August", "2026-08-15T19:00"),
    ("Dentist on 12 August", "12 August", "12 August, bring the form", "2026-08-12T09:00"),
])
def test_the_day_or_the_hour(client, line, old, new, due):
    note = _note(client, line)
    made = _offered(client, note)
    _edit(client, note, old, new)
    assert _now(client, made)[1] == due


def test_a_warning_a_month_ahead_keeps_its_distance_and_says_the_new_day(client):
    note = _note(client, "Passport expires 3 March 2027")
    made = _offered(client, note)
    text, was, _ = _now(client, made)
    assert "3 March 2027" in text and was[:10] == "2027-02-01"
    _edit(client, note, "3 March 2027", "13 March 2027")
    text, now, _ = _now(client, made)
    assert "13 March 2027" in text and now[:10] == "2027-02-11"


def test_only_the_line_that_changed_moves_its_reminder(client):
    note = _note(client, "Ring the plumber on 12 August\nBuy bulbs by 12 August")
    made = [client.post("/reminders", json={"text": t, "due_at": "2026-08-12T09:00:00Z", "entry_id": note}).json() for t in ("Ring the plumber", "Buy bulbs")]
    _edit(client, note, "bulbs by 12", "bulbs by 19")
    assert [_now(client, m)[1][:10] for m in made] == ["2026-08-12", "2026-08-19"]


@pytest.mark.parametrize("change", [("12 August", "20 July 2026"), ("Dentist on 12 August", "Something else entirely, 20 August")])
def test_a_day_gone_by_or_another_line_in_its_place_moves_nothing(client, change):
    note = _note(client, "Dentist on 12 August")
    made = _offered(client, note)
    assert "reminder_times" not in _edit(client, note, *change)
    assert _now(client, made)[1][:10] == "2026-08-12"


def test_one_moved_by_hand_stays_where_it_was_put(client):
    note = _note(client, "Dentist on 12 August")
    made = _offered(client, note)
    client.put(f"/reminders/{made['id']}", json={"due_at": "2026-08-11T18:00:00Z"})
    _edit(client, note, "12 August", "20 August")
    assert _now(client, made)[1] == "2026-08-11T18:00"


def test_the_box_ticked_in_the_note_finishes_the_reminder_named_without_its_day(client):
    note = _note(client, "House jobs\n- [ ] Ring the plumber on 8 August\n- [ ] Buy bulbs by 12 August")
    plumber = _offered(client, note)
    bulbs = _offered(client, note)
    _edit(client, note, "- [ ] Buy", "- [x] Buy")
    assert (_now(client, plumber)[2], _now(client, bulbs)[2]) == (False, True)
    _edit(client, note, "- [x] Buy", "- [ ] Buy")
    assert _now(client, bulbs)[2] is False
