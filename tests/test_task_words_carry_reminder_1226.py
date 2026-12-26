"""A task line and its reminder stay one thing when the note itself is edited: the box ticked in the text finishes the
reminder, unticked reopens it, and new words go to the reminder too. Before, only the Tasks view and the reminder's own
Done did that, so an action item ticked in the meeting's note went on ringing."""

from __future__ import annotations

from datetime import datetime

import pytest

from tessellate.core.database import Reminder
from tests._clock import SUITE_NOW, pin_clock

LIST = "# Boat day\n\n- [ ] Send the deposit form @Priya by Friday\n- [ ] Book the ferry\n- [ ] Draft the running order\n"


@pytest.fixture(autouse=True)
def _suite_clock(monkeypatch):
    pin_clock(monkeypatch, SUITE_NOW)


def _note(client, content: str = LIST) -> int:
    return client.post("/entries", json={"content": content}).json()["id"]


def _remind(client, note: int, text: str, when: str = "tomorrow at 9am", **more) -> dict:
    line = next(a["line"] for a in client.get(f"/entries/{note}/meeting").json()["actions"] if a["text"] == text)
    made = client.post(f"/entries/{note}/meeting/remind", json={"line": line, "when": when}).json()
    if more:
        client.put(f"/reminders/{made['id']}", json=more)
    return made


def _edit(client, note: int, old: str, new: str) -> dict:
    content = client.get(f"/entries/{note}").json()["content"]
    assert old in content
    answer = client.put(f"/entries/{note}", json={"content": content.replace(old, new)})
    assert answer.status_code == 200, answer.text
    return answer.json()


def _reminder(client, made: dict) -> dict:
    return client.get(f"/reminders/{made['id']}").json()


def test_a_box_ticked_in_the_note_finishes_its_reminder_and_unticked_reopens_it(client) -> None:
    note = _note(client)
    made = _remind(client, note, "Book the ferry")
    saved = _edit(client, note, "- [ ] Book the ferry", "- [x] Book the ferry")
    assert _reminder(client, made)["done"] is True
    assert saved["reminders_moved"] == 1
    _edit(client, note, "- [x] Book the ferry", "- [ ] Book the ferry")
    assert _reminder(client, made)["done"] is False


def test_new_words_on_the_line_are_the_reminders_too(client) -> None:
    note = _note(client)
    made = _remind(client, note, "Book the ferry")
    _edit(client, note, "Book the ferry", "Book the ferry and two bikes")
    assert _reminder(client, made)["text"] == "Book the ferry and two bikes"
    rows = client.get(f"/entries/{note}/meeting").json()["actions"]
    assert next(a for a in rows if "ferry" in a["text"])["reminder_id"] == made["id"]


def test_words_and_tick_in_one_edit(client) -> None:
    note = _note(client)
    made = _remind(client, note, "Book the ferry")
    _edit(client, note, "- [ ] Book the ferry", "- [x] Book the ferry for four")
    after = _reminder(client, made)
    assert (after["text"], after["done"]) == ("Book the ferry for four", True)


def test_the_day_in_the_words_moves_the_reminder_that_was_set_from_it(client) -> None:
    note = _note(client)
    made = _remind(client, note, "Send the deposit form @Priya by Friday", when="")
    _edit(client, note, "by Friday", "by Monday")
    after = _reminder(client, made)
    assert after["text"].endswith("by Monday")
    #: The suite's day is a Saturday, so the coming Monday is before the coming Friday.
    assert (made["due_at"][:10], after["due_at"][:10]) == ("2026-08-07", "2026-08-03")
    assert after["due_at"][11:16] == made["due_at"][11:16]


def test_a_time_set_by_hand_stays_when_the_words_change(client) -> None:
    note = _note(client)
    made = _remind(client, note, "Send the deposit form @Priya by Friday", when="tomorrow at 7am")
    _edit(client, note, "by Friday", "by Monday")
    assert _reminder(client, made)["due_at"] == made["due_at"]


def test_another_task_in_its_place_does_not_take_its_reminder(client) -> None:
    note = _note(client)
    made = _remind(client, note, "Book the ferry")
    _edit(client, note, "- [ ] Book the ferry", "- [x] Water the plants")
    after = _reminder(client, made)
    assert (after["text"], after["done"]) == ("Book the ferry", False)


def test_a_line_moved_or_added_above_changes_nothing(client) -> None:
    note = _note(client)
    made = _remind(client, note, "Book the ferry")
    saved = _edit(client, note, "- [ ] Send", "- [ ] Ring the harbour\n- [ ] Send")
    after = _reminder(client, made)
    assert (after["text"], after["done"], after["due_at"]) == ("Book the ferry", False, made["due_at"])
    assert "reminders_moved" not in saved


def test_two_tasks_with_one_wording_are_left_alone(client) -> None:
    note = _note(client, "- [ ] Book the ferry\n- [ ] Book the ferry\n")
    made = _remind(client, note, "Book the ferry")
    content = "- [x] Book the ferry\n- [ ] Book the ferry\n"
    client.put(f"/entries/{note}", json={"content": content})
    assert _reminder(client, made)["done"] is False


def test_a_repeating_reminder_rolls_on_and_is_not_finished(client) -> None:
    note = _note(client)
    made = _remind(client, note, "Book the ferry", recurring="weekly")
    _edit(client, note, "- [ ] Book the ferry", "- [x] Book the ferry")
    after = _reminder(client, made)
    assert after["done"] is False and after["due_at"] > made["due_at"]


def test_the_tasks_view_still_says_what_it_moved(client) -> None:
    note = _note(client)
    made = _remind(client, note, "Book the ferry")
    line = LIST.split("\n").index("- [ ] Book the ferry")
    out = client.post(f"/note-tasks/{note}/tick", json={"line": line, "text": "Book the ferry", "done": True})
    assert out.status_code == 200, out.text
    assert [m["id"] for m in out.json()["reminders"]] == [made["id"]]


def test_a_priority_mark_or_a_summarys_citation_does_not_part_them(client) -> None:
    lines = "# Sync\n\n- [ ] Book the ferry !high\n- [ ] Send the plan @Sam, from “Sam said he would send the plan”\n"
    note = _note(client, lines)
    rows = client.get(f"/entries/{note}/meeting").json()["actions"]
    assert [r["text"] for r in rows] == ["Book the ferry", "Send the plan @Sam"]
    made = [_remind(client, note, r["text"]) for r in rows]
    listed = {t["text"]: t for p in client.get("/note-tasks").json()["projects"] for t in p["tasks"]}
    assert sorted(t["reminder_id"] for t in listed.values()) == sorted(m["id"] for m in made)
    client.put(f"/reminders/{made[1]['id']}", json={"done": True})
    assert "- [x] Send the plan @Sam, from" in client.get(f"/entries/{note}").json()["content"]
    _edit(client, note, "- [ ] Book the ferry !high", "- [x] Book the ferry")
    assert _reminder(client, made[0])["done"] is True


def test_the_sheets_box_is_ticked_through_the_tasks_own_route(client) -> None:
    note = _note(client, "# Sync\n\n- [ ] Book the ferry !high\n")
    (row,) = client.get(f"/entries/{note}/meeting").json()["actions"]
    made = _remind(client, note, "Book the ferry")
    answer = client.post(f"/note-tasks/{note}/tick", json={"line": row["line"], "text": row["words"], "done": True})
    assert answer.status_code == 200, answer.text
    assert client.get(f"/entries/{note}/meeting").json()["actions"][0]["done"] is True
    assert _reminder(client, made)["done"] is True


def test_a_picked_name_is_said_without_its_brackets_and_still_joins(client) -> None:
    made = client.post("/meetings", json={"title": "Sync", "when": "2026-08-01 09:00", "attendees": ["Priya Shah"]}).json()["id"]
    client.post(f"/entries/{made}/meeting/append", json={"section": "Action items", "lines": ["- [ ] Send [[@Priya Shah]] the form by 2026-08-07"]})
    row = client.get(f"/entries/{made}/meeting").json()["actions"][0]
    assert row["text"] == "Send @Priya Shah the form by 2026-08-07"
    reminder = client.post(f"/entries/{made}/meeting/remind", json={"line": row["line"]}).json()
    assert reminder["text"] == row["text"]
    assert client.get(f"/entries/{made}/meeting").json()["actions"][0]["reminder_id"] == reminder["id"]


def test_unticking_in_tasks_reopens_the_last_reminder_and_only_that(client, session) -> None:
    note = _note(client, "# Sync\n\n- [x] Water the plants\n")
    for day in (3, 9):
        session.add(Reminder(text="Water the plants", due_at=datetime(2026, 8, day, 9), entry_id=note, done=True))
    session.commit()
    answer = client.post(f"/note-tasks/{note}/tick", json={"line": 2, "text": "Water the plants", "done": False}).json()
    assert [(r["before"], r["after"]) for r in answer["reminders"]] == [({"done": True}, {"done": False})]
    states = {r["due_at"][:10]: r["done"] for r in client.get("/reminders").json()}
    assert states == {"2026-08-03": True, "2026-08-09": False}


def test_an_undo_pressed_after_the_note_was_edited_again_is_refused(client):
    client.post("/entries", json={"content": "# Trip\n\n- [ ] Book the ferry"})
    saved = client.post("/note-tasks/1/tick", json={"line": 2, "text": "Book the ferry", "done": True}).json()
    client.put("/entries/1", json={"content": saved["content"] + "\n\nThe ferry is at nine."})
    late = client.put("/entries/1", json={"content": saved["before"], "base_hash": saved["content_hash"]})
    assert late.status_code == 409
    client.put("/entries/1", json={"content": saved["content"]})
    undone = client.put("/entries/1", json={"content": saved["before"], "base_hash": saved["content_hash"]})
    assert undone.status_code == 200
    assert undone.json()["content_hash"] == saved["before_hash"]


def test_each_rewording_is_followed_and_a_time_moved_by_hand_afterwards_is_not(client, monkeypatch) -> None:
    pin_clock(monkeypatch, datetime(2026, 12, 14, 10, 0))
    note = _note(client)
    made = _remind(client, note, "Send the deposit form @Priya by Friday", when="")
    pin_clock(monkeypatch, datetime(2026, 12, 24, 10, 0))
    days = [made["due_at"][:10]]
    for old, new in (("by Friday", "by Monday"), ("by Monday", "by Tuesday"), ("by Tuesday", "by Wednesday")):
        _edit(client, note, old, new)
        days.append(_reminder(client, made)["due_at"][:10])
    assert days == ["2026-12-18", "2026-12-28", "2026-12-29", "2026-12-30"]
    client.put(f"/reminders/{made['id']}", json={"due_at": "2027-01-08T09:00:00Z"})
    _edit(client, note, "by Wednesday", "by Thursday")
    assert _reminder(client, made)["due_at"][:10] == "2027-01-08"
