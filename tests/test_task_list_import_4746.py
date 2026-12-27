"""Source text: only the button and the toast's Undo are read; every import runs against the app.

L-general-4746: a Todoist list, or any CSV with a name, a date and a project, into Tasks.

Nothing brought tasks in from another app: seven sources gave notes and none gave
tasks. A project is a note of `- [ ]` lines, a date is a reminder on it."""

from __future__ import annotations

import io
import zipfile
from datetime import datetime, timezone
from pathlib import Path

import pytest

from tessellate.entry import task_import, task_lines
from tests._app_js import frontend_text

NOW = datetime(2026, 12, 22, 9, 0, tzinfo=timezone.utc)
HEAD = "TYPE,CONTENT,DESCRIPTION,PRIORITY,INDENT,AUTHOR,RESPONSIBLE,DATE,DATE_LANG,TIMEZONE\n"
TODOIST = (
    "\ufeff" + HEAD
    + "meta,view_style=board,,,,,,,,\n"
    + 'task,Book the hall @phone,"Ask for Sam\nBring - [ ] the form",1,1,B (1),,2030-01-05 14:00,en,Europe/London\n'
    + "task,Pay the deposit,,4,2,B (1),,,en,\n"
    + 'note,"Ref 4411 [[file {""file_name"":""quote.pdf"",""file_url"":""https://x""}]]",,,,B (1),,,,\n'
    + ",,,,,,,,,\n"
    + "section,Food,,,,,,,,\n"
    + "task,Water the plants,,4,1,B (1),,every monday at 9am,en,\n"
    + "task,Old thing,,4,1,B (1),,2020-01-05,en,\n"
    + "task,Odd thing,,4,1,B (1),,every 15,en,\n"
)


def _read(name: str, text: str):  # noqa: ANN202
    return task_import.read([(name, text.encode())], NOW)


def test_a_todoist_project_is_a_note_of_tasks():
    got = _read("Party [2203306141].csv", TODOIST)
    (note,) = got.notes
    assert note.title == "Party" and note.body.startswith("# Party\n")
    hall, plants, old, odd = task_lines.parse(note.body)
    assert (hall["text"], hall["priority"], hall["done"]) == ("Book the hall #phone", "high", False)
    assert hall["notes"].split("\n") == ["Ask for Sam", "Bring - [ ] the form"]
    (deposit,) = hall["children"]
    assert deposit["text"] == "Pay the deposit" and deposit["notes"] == "Ref 4411 File: quote.pdf"
    assert deposit["priority"] == "normal"
    assert "## Food" in note.body.split("Water")[0]
    #: A date gone by, or one no rule reads, stays as words and is said.
    assert old["notes"] == "Due: 2020-01-05" and odd["notes"] == "Due: every 15"
    assert [line.rsplit(", so", 1)[0] for line in note.said] == [
        "Party, Old thing: its date, 2020-01-05, has passed",
        "Party, Odd thing: its date, every 15, was not read as a date",
    ]
    assert [(d["text"], d["recurring"]) for d in note.due] == [("Book the hall #phone", "none"), ("Water the plants", "weekly")]
    assert note.due[0]["due_at"] == datetime(2030, 1, 5, 14, 0, tzinfo=timezone.utc) and note.due[0]["priority"] == "high"
    assert plants["notes"] == "" and note.snippet.startswith("5 tasks, 2 with a reminder: Book the hall")


@pytest.mark.parametrize("text", [
    "Name,Due Date,Projects,Notes,Completed At\nCall Ann,2030-02-01,Home,By phone,\nFix tap,,Home,,2026-01-02\nPlan trip,,Away,,\n",
    "Exported tasks\n\nTitle,Due Date,List Name,Content,Status\nCall Ann,2030-02-01,Home,By phone,open\nFix tap,,Home,,Completed\nPlan trip,,Away,,\n",
    "name;date;project;notes;done\nCall Ann;2030-02-01;Home;By phone;no\nFix tap;;Home;;yes\nPlan trip;;Away;;\n",
])
def test_any_csv_with_a_name_a_date_and_a_project(text):
    home, away = _read("tasks.csv", text).notes
    assert (home.title, away.title) == ("Home", "Away")
    ann, tap = task_lines.parse(home.body)
    assert ann["notes"] == "By phone" and tap["done"] is True and not ann["done"]
    assert [d["text"] for d in home.due] == ["Call Ann"]


def test_what_is_not_a_task_list_is_said():
    got = _read("a.csv", "Amount,Shop\n3,Co-op\n")
    assert not got.notes and got.skipped == ["a.csv: no column names a task"]
    assert _read("b.csv", HEAD).skipped == ["b.csv: no tasks in it"]
    assert _read("c.pdf", "x").skipped == ["c.pdf: not a CSV file"]


def test_a_name_too_long_for_a_task_keeps_its_words():
    long = "word " * 100
    (task,) = task_lines.parse(_read("x.csv", f"Name,Date\n{long},\n").notes[0].body)
    assert len(task["text"]) <= task_lines.MAX_TASK and task["notes"] == long.strip()


def _post(client, files: list[tuple[str, bytes]], query: str = "") -> dict:
    got = client.post(f"/import/app?source=tasks{query}", files=[("files", (name, data, "text/csv")) for name, data in files])
    assert got.status_code in (200, 201), got.text
    return got.json()


def test_a_backup_zip_comes_in_once_with_its_due_times(client):
    held = io.BytesIO()
    with zipfile.ZipFile(held, "w") as archive:
        archive.writestr("Party [22].csv", TODOIST)
        archive.writestr("Work [23].csv", HEAD + "task,Send the bill,,2,1,,,,en,\n")
    files = [("backup.zip", held.getvalue())]
    seen = _post(client, files, "&dry_run=1")
    assert [row["title"] for row in seen["notes"]] == ["Party", "Work"] and seen["notes"][0]["snippet"].startswith("5 tasks")
    left = client.get("/reminders").json()
    assert left == []

    made = _post(client, files)
    assert made["imported"] == 2 and len(made["reminders"]) == 2
    projects = {p["title"]: p for p in client.get("/note-tasks").json()["projects"]}
    hall = projects["Party"]["tasks"][0]
    assert hall["due_at"].startswith("2030-01-05T14:00") and hall["reminder_id"] in made["reminders"]
    report = client.get(f"/import/reports/{made['report']}").json()
    assert [item["name"] for item in report["notes"]] == ["Party, Old thing", "Party, Odd thing"]

    again = _post(client, files)
    assert (again["imported"], again["already"], again["reminders"]) == (0, 2, [])


def test_undo_takes_the_reminders_too(client):
    #: L-general-10201: Undo is the server's, from the report, so it works after a reload too.
    made = _post(client, [("Party.csv", TODOIST)])
    assert made["reminders"] and client.get("/reminders").json()
    client.post(f"/import/reports/{made['report']}/undo")
    assert client.get("/reminders").json() == []


def test_the_way_in_is_where_the_others_are():
    assert 'source: "tasks"' in frontend_text("app-import.js")
    assert 'id="import-tasks"' in Path("frontend/surfaces/settings.html").read_text(encoding="utf-8")
