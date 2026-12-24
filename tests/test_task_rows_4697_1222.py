"""Source text: the undo direction and the preview strip run in the browser; the rest here is behaviour.

Tasks and lists hold together (LEDGER L-general-4697 to 4709, audit2 a-gap2)."""

from __future__ import annotations

import re
from datetime import timedelta
from pathlib import Path

import pytest

from tests._app_js import app_js_text
from tests._clock import SUITE_NOW, pin_clock

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture(autouse=True)
def _the_suites_clock(monkeypatch):  # noqa: ANN001, ANN202
    pin_clock(monkeypatch, SUITE_NOW)


def _note(client, content: str) -> int:  # noqa: ANN001
    return client.post("/entries", json={"content": content}).json()["id"]


def _remind(client, note: int, text: str, recurring: str = "none") -> dict:  # noqa: ANN001
    due = (SUITE_NOW + timedelta(days=1)).isoformat()
    return client.post("/reminders", json={"text": text, "due_at": due, "entry_id": note, "recurring": recurring}).json()


def _task(client, note: int, at: int = 0) -> dict:  # noqa: ANN001
    project = next(p for p in client.get("/note-tasks").json()["projects"] if p["entry_id"] == note)
    return project["tasks"][at]


def test_a_tick_on_a_repeating_task_rolls_it_on_and_leaves_it_open(client) -> None:  # noqa: ANN001
    note = _note(client, "# Garden\n\n- [ ] Water plants")
    reminder = _remind(client, note, "Water plants", "daily")
    task = _task(client, note)
    saved = client.post(f"/note-tasks/{note}/tick", json={"line": task["line"], "text": task["text"], "done": True}).json()
    assert saved["content"] == saved["before"]
    now = _task(client, note)
    assert not now["done"] and now["reminder_id"] == reminder["id"]
    assert now["due_at"] > task["due_at"]
    assert saved["next_due"] == now["due_at"]
    (moved,) = saved["reminders"]
    assert moved["before"]["due_at"] == task["due_at"] and moved["after"]["due_at"] == now["due_at"]


def test_a_tasks_priority_reaches_its_reminder(client) -> None:  # noqa: ANN001
    note = _note(client, "# Garden\n\n- [ ] Order seeds")
    reminder = _remind(client, note, "Order seeds")
    task = _task(client, note)
    saved = client.post(f"/note-tasks/{note}/priority", json={"line": task["line"], "text": task["text"], "priority": "high"}).json()
    got = next(r for r in client.get("/reminders").json() if r["id"] == reminder["id"])
    assert got["priority"] == "high"
    assert saved["reminders"] == [{"id": reminder["id"], "before": {"priority": "normal"}, "after": {"priority": "high"}}]


def test_a_new_project_stands_in_the_list_before_its_first_task(client) -> None:  # noqa: ANN001
    note = _note(client, "# Kitchen\n\n- [ ] ")
    project = next(p for p in client.get("/note-tasks").json()["projects"] if p["entry_id"] == note)
    assert project["tasks"] == [] and project["title"] == "Kitchen"
    client.post(f"/note-tasks/{note}/add", json={"text": "Paint"})
    assert client.get(f"/entries/{note}").json()["content"] == "# Kitchen\n\n- [ ] Paint"
    # A template's waiting box among other words is still not a project.
    other = _note(client, "# Daily\n\nHow did it go?\n\n- [ ] ")
    assert other not in [p["entry_id"] for p in client.get("/note-tasks").json()["projects"]]


def test_mark_all_done_ticks_every_task_and_rolls_the_repeating_one(client) -> None:  # noqa: ANN001
    note = _note(client, "# Garden\n\n- [ ] Water plants\n- [ ] Order seeds\n  - [ ] Beans")
    _remind(client, note, "Water plants", "daily")
    saved = client.post(f"/note-tasks/{note}/all-done").json()
    assert saved["content"] == "# Garden\n\n- [ ] Water plants\n- [x] Order seeds\n  - [x] Beans"
    assert len(saved["reminders"]) == 1


def test_a_project_is_renamed_on_its_heading(client) -> None:  # noqa: ANN001
    note = _note(client, "# Garden\n\n- [ ] Order seeds")
    saved = client.post(f"/note-tasks/{note}/name", json={"name": "Allotment"}).json()
    assert saved["content"] == "# Allotment\n\n- [ ] Order seeds" and saved["title"] == "Allotment"


def test_the_bell_names_the_task_that_was_ticked() -> None:
    """Source text: the toast and bell words are built in the browser."""
    js = app_js_text()
    assert '"Ticked a task"' not in js and '"Unticked a task"' not in js


def test_the_notes_strip_says_there_is_more_behind_its_edge() -> None:
    """Source text: the fade and arrows are drawn by the browser from this class."""
    html = (ROOT / "frontend/surfaces/notes.html").read_text()
    assert 'class="notes-subtabs tabs-line edge-fade scroll-row"' in html


def test_a_reminder_on_each_line_is_listed_then_made_together(client) -> None:  # noqa: ANN001
    said = {"text": "Call mum tomorrow at 9\nPay rent friday at 10\nWater plants in 3 days at 8", "tz_offset_minutes": 0}
    listed = client.post("/reminders/lines", json=said).json()
    assert len(listed["lines"]) == 3 and client.get("/reminders").json() == []
    made = client.post("/reminders/lines", json={**said, "save": True}).json()["reminders"]
    assert [r["text"] for r in made] == [line["text"] for line in listed["lines"]]
    bad = client.post("/reminders/lines", json={"text": "Call mum tomorrow at 9\nbuy milk", "save": True})
    assert bad.status_code in (422, 503) and len(client.get("/reminders").json()) == 3


def test_a_day_in_a_goals_words_is_offered_and_a_step_can_take_it(client) -> None:  # noqa: ANN001
    goal = client.post("/goals", json={"title": "Run a half marathon by 30 april", "items": [{"text": "Run 10k by 1 march"}, {"text": "Stretch"}]}).json()
    (got,) = client.get("/goals").json()["goals"]
    assert got["title_day"].endswith("-04-30")
    first, second = got["items"]
    assert first["day"].endswith("-03-01") and "day" not in second
    goal_id, item_id = goal["id"], first["id"]
    client.post(f"/goals/{goal_id}/items/{item_id}/remind", json={"due_at": f"{first['day']}T09:00:00Z"})
    assert "day" not in client.get("/goals").json()["goals"][0]["items"][0]
    assert [r["text"] for r in client.get("/reminders").json()] == ["Run 10k by 1 march"]


def test_a_priority_mark_is_not_read_back(client) -> None:  # noqa: ANN001
    """Source text: the preview strip runs in the browser; the chat half is behaviour."""
    _note(client, "# Chores\n\n- [ ] Mow lawn !high tomorrow")
    said = client.post("/chat", json={"question": "What do I need to do tomorrow?"}).json()["ai_response"]
    assert "Mow lawn" in said and "!high" not in said
    said = client.post("/chat", json={"question": "What is in my Chores note?"}).json()["ai_response"]
    assert "Mow lawn" in said and "!high" not in said
    assert "!(high|low)" in app_js_text().split("function stripMarkdownPreview")[1][:600]


def test_undo_of_a_new_reminder_bins_it() -> None:
    """Source text: the Undo stack lives in the browser."""
    #: `restored` says which way the act went: making one is true, or Undo restores what was never binned.
    calls = re.findall(r'pushBinPairUndo\("Set a reminder"[^\n]*?restore`, (true|false)', app_js_text())
    assert len(calls) >= 3 and set(calls) == {"true"}
