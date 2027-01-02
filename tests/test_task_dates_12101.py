"""L-general-12101: a vault's tasks keep their due days. "- [ ] Order timber 📅 2027-01-04" came in as words alone: no due
time in Tasks, no reminder, and the sign and the date read out in the task's name."""

from __future__ import annotations

import io
import zipfile
from datetime import datetime, timezone

import pytest

from tessellate.core import task_marks
from tessellate.entry import task_lines
from tests._clock import pin_clock

NOW = datetime(2026, 12, 27, 9, 0, tzinfo=timezone.utc)


@pytest.mark.parametrize("line, when", [
    ("Order timber 📅 2027-01-04", "2027-01-04"),
    ("Order timber ⏳ 2027-01-02 📅 2027-01-04", "2027-01-04"),
    ("Order timber ⏳ 2027-01-02", "2027-01-02"),
    ("Order timber ⏫ 🔁 every week 📅 2027-01-04 ➕ 2026-12-01", "2027-01-04 every week"),
    ("Order timber 🔁 every month when done 📅 2027-01-04", "2027-01-04 every month"),
    ("Order timber [due:: 2027-01-04] [repeat:: every week]", "2027-01-04 every week"),
    ("Order timber (due:: 2027-01-04)", "2027-01-04"),
    ("Order timber (@2027-01-04 09:30)", "2027-01-04 09:30"),
    ("Order timber @{2027-01-04} @@{14:00}", "2027-01-04 14:00"),
    ("Order timber @2027-01-04", "2027-01-04"),
])
def test_each_app_s_way_of_writing_a_due_day_is_read_and_not_said(line, when):
    assert task_marks.when(line) == when
    assert task_lines.shown(line) == "Order timber"


@pytest.mark.parametrize("line", ["Meet at 9 📅", "Write to sam@2027-01-04.example", "The due:: field, explained", "Call Sam on 2027-01-04", "🔁 the pipes"])
def test_words_that_only_look_like_it_are_left_alone(line):
    assert task_lines.shown(line) == line


def test_the_marks_stay_on_the_line_when_the_task_is_changed():
    text = "- [ ] Order timber ⏫ 📅 2027-01-04"
    assert task_lines.rename(text, 0, "Order timber", "Order oak") == "- [ ] Order oak ⏫ 📅 2027-01-04"
    assert task_lines.prioritise(text, 0, "Order timber", "low") == "- [ ] Order timber !low 📅 2027-01-04"
    assert task_lines.prioritise(text, 0, "Order timber", "normal") == "- [ ] Order timber 📅 2027-01-04"
    assert task_lines.tick(text, 0, "Order timber", True) == "- [x] Order timber ⏫ 📅 2027-01-04"
    assert task_lines.park(text, 0, "Order timber", True) == "- [ ] Order timber ⏫ 📅 2027-01-04 #someday"
    assert task_lines.parse(text)[0]["priority"] == "high"


def _vault(**notes) -> bytes:
    made = io.BytesIO()
    with zipfile.ZipFile(made, "w") as archive:
        for name, text in notes.items():
            archive.writestr(f"Vault/{name}.md", text)
    return made.getvalue()


def test_a_vault_s_dated_tasks_are_due_in_tasks(client, monkeypatch):
    pin_clock(monkeypatch, NOW)
    vault = _vault(Shed="# Shed\n\n- [ ] Order timber ⏫ 📅 2027-01-04\n- [x] Draw it 📅 2027-01-04\n- [ ] Sweep up 📅 2026-12-01\n- [ ] Buy nails 📅 2026-12-27\n- [ ] Paint\n")
    done = client.post("/import/app?source=obsidian", files={"files": ("vault.zip", vault, "application/zip")})
    assert done.status_code == 201, done.text
    assert len(done.json()["reminders"]) == 2
    tasks = {t["text"]: t for project in client.get("/note-tasks").json()["projects"] for t in project["tasks"]}
    assert tasks["Order timber"]["due_at"].startswith("2027-01-04T09:00") and tasks["Order timber"]["priority"] == "high"
    assert tasks["Buy nails"]["due_at"].startswith("2026-12-27T10:00"), "due today is still today"
    assert "due_at" not in tasks["Sweep up"] and "due_at" not in tasks["Paint"]
    said = client.get(f"/import/reports/{done.json()['report']}").json()
    assert said["beside"]["reminders"] == 2, "the report counts them"
    [late] = [row for row in said["notes"] if "day gone by" in row["name"]]
    assert late == {"name": "1 open task was due on a day gone by, so it has no reminder", "reason": "Sweep up"}
    [note] = client.get("/entries").json()
    assert "⏫ 📅 2027-01-04" in note["content"], "the vault's own words are kept"


def test_a_new_day_on_the_line_moves_its_reminder(client, monkeypatch):
    pin_clock(monkeypatch, NOW)
    vault = _vault(Shed="- [ ] Order timber 📅 2027-01-04\n- [ ] Paint\n")
    client.post("/import/app?source=obsidian", files={"files": ("vault.zip", vault, "application/zip")})
    [note] = client.get("/entries").json()
    client.put(f"/entries/{note['id']}", json={"content": note["content"].replace("01-04", "01-11")})
    [project] = client.get("/note-tasks").json()["projects"]
    assert project["tasks"][0]["due_at"].startswith("2027-01-11T09:00")
    line = {"line": project["tasks"][0]["line"], "text": "Order timber", "done": True}
    ticked = client.post(f"/note-tasks/{note['id']}/tick", json=line)
    assert ticked.status_code == 200, ticked.text
    assert client.get("/reminders").json() == [] or all(r["done"] for r in client.get("/reminders").json())


def test_a_plain_markdown_file_s_dated_tasks_are_due_too(client, monkeypatch):
    pin_clock(monkeypatch, NOW)
    text = b"- [ ] Order timber [due:: 2027-01-04]\n- [ ] Paint\n"
    client.post("/import/markdown", files={"files": ("Shed.md", text, "text/markdown")})
    [row] = client.get("/reminders").json()
    assert row["text"] == "Order timber" and row["due_at"].startswith("2027-01-04T09:00")
