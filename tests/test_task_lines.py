"""Tasks (L-general-992): a task is a checklist line in a note.

The owner's decision: tasks beyond checklists, with sub-tasks, projects and
someday, built on notes and their checklists. A sub-task is a box indented
under a box, a project is the note that holds the boxes, someday is the
`#someday` word on a line (or the note's `someday` tag), and a reminder on the
note whose words are the task's is that task's due time.
"""

from __future__ import annotations

from datetime import timedelta

import pytest

from tessellate.core.content_hash import content_hash
from tessellate.core.database import utcnow
from tessellate.entry import tagnames, task_lines
from tests._clock import SUITE_NOW, pin_clock

@pytest.fixture(autouse=True)
def _suite_clock(monkeypatch):
    """The reminders below are due two days from the fixed instant, and the app reads the same one."""
    pin_clock(monkeypatch, SUITE_NOW)


NOTE = """# Shed rebuild

Some words first.

- [ ] Order timber
  - [x] Measure the walls
  - [ ] Ring the yard
- [x] Clear the site
- [ ] Paint it green #someday

```
- [ ] not a task, code
```
"""


def test_a_box_under_a_box_is_its_sub_task():
    tasks = task_lines.parse(NOTE)
    assert [t["text"] for t in tasks] == ["Order timber", "Clear the site", "Paint it green"]
    timber = tasks[0]
    assert [(c["text"], c["done"]) for c in timber["children"]] == [("Measure the walls", True), ("Ring the yard", False)]
    assert timber["line"] == 4 and timber["children"][1]["line"] == 6


def test_someday_is_a_word_on_the_line_and_never_shown_in_the_text():
    paint = task_lines.parse(NOTE)[2]
    assert paint["someday"] is True and paint["text"] == "Paint it green"
    assert task_lines.parse(NOTE)[0]["someday"] is False


def test_a_fenced_block_holds_no_tasks():
    assert "not a task, code" not in str(task_lines.parse(NOTE))


def test_counts_leave_someday_out_of_open():
    assert task_lines.counts(task_lines.parse(NOTE)) == {"open": 2, "done": 2, "someday": 1}
    assert task_lines.counts(task_lines.parse(NOTE), parked=True) == {"open": 0, "done": 2, "someday": 3}


def test_tick_rewrites_one_line_and_nothing_else():
    out = task_lines.tick(NOTE, 6, "Ring the yard", True)
    assert out.split("\n")[6] == "  - [x] Ring the yard"
    assert [a for a, b in zip(out.split("\n"), NOTE.split("\n")) if a != b] == ["  - [x] Ring the yard"]
    assert task_lines.tick(out, 6, "Ring the yard", False) == NOTE


def test_tick_follows_a_line_that_moved_and_refuses_one_that_is_gone():
    moved = "A new first line\n" + NOTE
    assert moved and task_lines.tick(moved, 6, "Ring the yard", True).split("\n")[7] == "  - [x] Ring the yard"
    with pytest.raises(LookupError):
        task_lines.tick(NOTE, 6, "Something else", True)


def test_a_sub_task_goes_under_its_parent_after_the_last_child():
    out = task_lines.add(NOTE, "Pay the deposit", under=(4, "Order timber")).split("\n")
    assert out[7] == "  - [ ] Pay the deposit" and out[8] == "- [x] Clear the site"


def test_a_new_task_goes_after_the_last_box_or_at_the_end():
    out = task_lines.add(NOTE, "Hang the door").split("\n")
    assert out[9] == "- [ ] Hang the door"
    assert task_lines.add("# Plain note", "First thing") == "# Plain note\n\n- [ ] First thing"
    #: A new line never starts a second box or a heading.
    assert task_lines.add("x", "one\n- [ ] two") == "x\n\n- [ ] one - [ ] two"


def test_park_adds_and_takes_away_the_word():
    parked = task_lines.park(NOTE, 4, "Order timber", True)
    assert parked.split("\n")[4] == "- [ ] Order timber #someday"
    assert task_lines.park(parked, 4, "Order timber", False) == NOTE


def _note(client, text, **extra):
    made = client.post("/entries", json={"content": text, "category": "Ideas", **extra})
    assert made.status_code in (200, 201), made.text
    return made.json()


def test_the_list_groups_tasks_by_the_note_that_holds_them(client):
    shed = _note(client, NOTE)
    _note(client, "No boxes here")
    _note(client, "# One day\n\n- [ ] Learn the cello", tags=["someday"])
    body = client.get("/note-tasks").json()
    by_title = {p["title"]: p for p in body["projects"]}
    assert set(by_title) == {"Shed rebuild", "One day"}
    assert by_title["Shed rebuild"]["entry_id"] == shed["id"]
    assert by_title["Shed rebuild"]["counts"] == {"open": 2, "done": 2, "someday": 1}
    assert by_title["One day"]["someday"] is True and by_title["One day"]["counts"]["someday"] == 1
    assert body["counts"] == {"open": 2, "done": 2, "someday": 2}


def test_a_binned_note_has_no_tasks(client):
    shed = _note(client, NOTE)
    client.delete(f"/entries/{shed['id']}")
    listed = client.get("/note-tasks").json()
    assert listed["projects"] == []


def test_ticking_saves_the_note_with_a_revision(client):
    shed = _note(client, NOTE)
    eid = shed["id"]  # a plain hole, so tests/test_routes_named.py reads the path
    done = client.post(f"/note-tasks/{eid}/tick", json={"line": 6, "text": "Ring the yard", "done": True})
    assert done.status_code == 200, done.text
    assert done.json()["counts"] == {"open": 1, "done": 3, "someday": 1}
    #: The Undo's two bodies: the note before and after.
    assert done.json()["before"] == NOTE and "  - [x] Ring the yard" in done.json()["content"]
    saved = client.get(f"/entries/{shed['id']}").json()
    assert "  - [x] Ring the yard" in saved["content"]
    gone = client.post(f"/note-tasks/{eid}/tick", json={"line": 6, "text": "No such line", "done": True})
    assert gone.status_code == 409


def test_adding_and_parking_through_the_route(client):
    shed = _note(client, NOTE)
    eid = shed["id"]  # a plain hole, so tests/test_routes_named.py reads the path
    added = client.post(f"/note-tasks/{eid}/add", json={"text": "Pay the deposit", "under_line": 4, "under_text": "Order timber"})
    assert added.status_code == 200, added.text
    assert [c["text"] for c in added.json()["tasks"][0]["children"]][-1] == "Pay the deposit"
    parked = client.post(f"/note-tasks/{eid}/someday", json={"line": 4, "text": "Order timber", "someday": True})
    assert parked.json()["tasks"][0]["someday"] is True


def test_a_private_note_keeps_its_tasks_to_itself(client, session):
    from tessellate.core.database import Entry

    shed = _note(client, NOTE)
    eid = shed["id"]  # a plain hole, so tests/test_routes_named.py reads the path
    session.get(Entry, shed["id"]).is_private = True
    session.commit()
    listed = client.get("/note-tasks").json()
    assert listed["projects"] == []
    refused = client.post(f"/note-tasks/{eid}/tick", json={"line": 6, "text": "Ring the yard", "done": True})
    assert refused.status_code == 404


def test_a_reminder_with_the_tasks_words_is_its_due_time_and_ticks_with_it(client):
    shed = _note(client, NOTE)
    eid = shed["id"]  # a plain hole, so tests/test_routes_named.py reads the path
    due = (utcnow() + timedelta(days=2)).isoformat()
    made = client.post("/reminders", json={"text": "order timber", "due_at": due, "entry_id": shed["id"]})
    assert made.status_code in (200, 201), made.text
    timber = client.get("/note-tasks").json()["projects"][0]["tasks"][0]
    assert timber["reminder_id"] == made.json()["id"] and timber["due_at"]
    client.post(f"/note-tasks/{eid}/tick", json={"line": 4, "text": "Order timber", "done": True})
    reminders = client.get("/reminders?include_done=true").json()
    assert next(r for r in reminders if r["id"] == made.json()["id"])["done"] is True


def test_completing_the_reminder_ticks_the_task(client):
    shed = _note(client, NOTE)
    due = (utcnow() + timedelta(days=2)).isoformat()
    made = client.post("/reminders", json={"text": "Ring the yard", "due_at": due, "entry_id": shed["id"]}).json()
    completed = client.post(f"/reminders/{made['id']}/complete")
    assert completed.status_code == 200
    saved = client.get(f"/entries/{shed['id']}").json()
    assert "  - [x] Ring the yard" in saved["content"]


def test_the_list_reads_at_most_its_limit_of_notes(client):
    """The list is bounded (tests/test_list_limits.py): `limit` notes, newest edit first, and `more` says some were left."""
    _note(client, NOTE)
    _note(client, "# Second\n\n- [ ] Water the plants")
    capped = client.get("/note-tasks?limit=1").json()
    assert [p["title"] for p in capped["projects"]] == ["Second"] and capped["more"] is True
    assert client.get("/note-tasks").json()["more"] is False


def test_rename_changes_the_words_and_keeps_the_box_and_its_tag():
    out = task_lines.rename(NOTE, 6, "Ring the yard", "  Ring   the yard  today ")
    assert out.split("\n")[6] == "  - [ ] Ring the yard today"
    parked = task_lines.rename(NOTE, 8, "Paint it green", "Paint it blue")
    assert parked.split("\n")[8] == "- [ ] Paint it blue #someday"
    with pytest.raises(ValueError):
        task_lines.rename(NOTE, 6, "Ring the yard", "   ")


def test_remove_takes_the_line_and_its_sub_tasks_and_nothing_else():
    out = task_lines.remove(NOTE, 4, "Order timber").split("\n")
    assert "Order timber" not in "\n".join(out) and "Measure the walls" not in "\n".join(out)
    assert "- [x] Clear the site" in out and out[2] == "Some words first." or "Some words first." in out
    leaf = task_lines.remove(NOTE, 6, "Ring the yard").split("\n")
    assert len(leaf) == len(NOTE.split("\n")) - 1 and "  - [x] Measure the walls" in leaf
    with pytest.raises(LookupError):
        task_lines.remove(NOTE, 6, "Something else")


def test_rename_and_delete_through_the_route_with_the_undo_bodies(client):
    shed = _note(client, NOTE)
    eid = shed["id"]  # a plain hole, so tests/test_routes_named.py reads the path
    named = client.post(f"/note-tasks/{eid}/rename", json={"line": 6, "text": "Ring the yard", "new_text": "Phone the yard"})
    assert named.status_code == 200, named.text
    assert named.json()["before"] == NOTE and "  - [ ] Phone the yard" in named.json()["content"]
    gone = client.post(f"/note-tasks/{eid}/delete", json={"line": 4, "text": "Order timber"})
    assert gone.status_code == 200, gone.text
    assert gone.json()["before"] != gone.json()["content"] and "Order timber" not in gone.json()["content"]
    again = client.post(f"/note-tasks/{eid}/delete", json={"line": 4, "text": "Order timber"})
    assert again.status_code == 409


def test_priority_is_a_mark_on_the_line_and_never_in_the_words(client):
    shed = _note(client, "# Shed\n\n- [ ] Order timber !high\n- [ ] Sweep up !low #someday\n- [ ] Plain")
    eid = shed["id"]  # a plain hole, so tests/test_routes_named.py reads the path
    tasks = client.get("/note-tasks").json()["projects"][0]["tasks"]
    assert [(t["text"], t["priority"], t["someday"]) for t in tasks] == [("Order timber", "high", False), ("Sweep up", "low", True), ("Plain", "normal", False)]
    ticked = client.post(f"/note-tasks/{eid}/tick", json={"line": 2, "text": "Order timber", "done": True})
    assert "- [x] Order timber !high" in ticked.json()["content"]
    set_ = client.post(f"/note-tasks/{eid}/priority", json={"line": 4, "text": "Plain", "priority": "high"})
    assert "- [ ] Plain !high" in set_.json()["content"]
    cleared = client.post(f"/note-tasks/{eid}/priority", json={"line": 2, "text": "Order timber", "priority": "normal"})
    assert "Order timber !high" not in cleared.json()["content"]


def test_park_and_rename_keep_the_priority_mark():
    note = "- [ ] Pay rent !high"
    assert task_lines.park(note, 0, "Pay rent", True) == "- [ ] Pay rent !high #someday"
    assert task_lines.rename(note, 0, "Pay rent", "Pay the rent") == "- [ ] Pay the rent !high"
    assert task_lines.prioritise(note, 0, "Pay rent", "low") == "- [ ] Pay rent !low"
    assert task_lines.prioritise(note, 0, "Pay rent", "normal") == "- [ ] Pay rent"


def _soon(client, words, entry_id):
    due = (utcnow() + timedelta(days=2)).isoformat()
    return client.post("/reminders", json={"text": words, "due_at": due, "entry_id": entry_id}).json()


def _reminder(client, reminder_id):
    return next(r for r in client.get("/reminders?include_done=true").json() if r["id"] == reminder_id)


def test_a_tick_says_which_reminder_it_completed_and_its_undo_opens_it_again(client):
    """hunt-daily 1222: Undo put the note back and left the reminder done, so the task lost its due time."""
    shed = _note(client, NOTE)
    eid = shed["id"]  # a plain hole, so tests/test_routes_named.py reads the path
    made = _soon(client, "Ring the yard", eid)
    done = client.post(f"/note-tasks/{eid}/tick", json={"line": 6, "text": "Ring the yard", "done": True}).json()
    assert done["reminders"] == [{"id": made["id"], "before": {"done": False}, "after": {"done": True}}]
    client.put(f"/entries/{eid}", json={"content": done["before"]})
    client.put(f"/reminders/{made['id']}", json={**done["reminders"][0]["before"], "restore": True})
    assert _reminder(client, made["id"])["done"] is False
    now = client.get(f"/entries/{eid}").json()
    assert now["content"] == NOTE


def test_the_reminders_tick_box_ticks_the_task_and_reopening_unticks_it(client):
    """The Reminders tab completes a one-off with a PUT; only /complete reached the note (hunt-daily 1222)."""
    shed = _note(client, NOTE)
    eid = shed["id"]
    made = _soon(client, "Ring the yard", eid)
    client.put(f"/reminders/{made['id']}", json={"done": True})
    now = client.get(f"/entries/{eid}").json()
    assert "  - [x] Ring the yard" in now["content"]
    client.put(f"/reminders/{made['id']}", json={"done": False, "restore": True})
    now = client.get(f"/entries/{eid}").json()
    assert "  - [ ] Ring the yard" in now["content"]


def test_a_renamed_task_keeps_its_due_time(client):
    shed = _note(client, NOTE)
    eid = shed["id"]
    made = _soon(client, "Ring the yard", eid)
    out = client.post(f"/note-tasks/{eid}/rename", json={"line": 6, "text": "Ring the yard", "new_text": "Phone the yard !high"}).json()
    phoned = next(t for t in task_lines.flat(out["tasks"]) if t["text"] == "Phone the yard")
    assert phoned["reminder_id"] == made["id"]
    assert out["reminders"] == [{"id": made["id"], "before": {"text": "Ring the yard"}, "after": {"text": "Phone the yard"}}]


def test_a_moved_task_takes_its_sub_tasks_its_marks_and_its_reminders(client):
    """Changing a task's project added its words to the other note and deleted the line with
    everything under it: the sub-tasks were lost (hunt-daily 1222)."""
    trip = _note(client, "# Trip\n\n- [ ] Pack !high #someday\n  - [ ] Tape\n    - [x] Scissors\n- [ ] Fly")
    away = _note(client, "# Away\n\n- [ ] Book\n\nLast words.")
    eid, to = trip["id"], away["id"]
    made = _soon(client, "Tape", eid)
    out = client.post(f"/note-tasks/{eid}/to-note", json={"line": 2, "text": "Pack", "to_entry": to})
    assert out.status_code == 200, out.text
    now = client.get(f"/entries/{eid}").json()
    assert now["content"] == "# Trip\n\n- [ ] Fly"
    landed = client.get(f"/entries/{to}").json()["content"]
    assert landed == "# Away\n\n- [ ] Book\n- [ ] Pack !high #someday\n  - [ ] Tape\n    - [x] Scissors\n\nLast words."
    moved = out.json()["to"]
    #: The two bodies of the Undo, each with the hash that has it refused once the note was edited again.
    assert moved == {"entry_id": to, "before": away["content"], "before_hash": content_hash(away["content"]), "content": landed, "content_hash": content_hash(landed)}
    assert out.json()["reminders"] == [{"id": made["id"], "before": {"entry_id": eid}, "after": {"entry_id": to}}]
    assert _reminder(client, made["id"])["entry_id"] == to
    client.put(f"/reminders/{made['id']}", json={"entry_id": eid, "restore": True})
    assert _reminder(client, made["id"])["entry_id"] == eid
    refused = client.post(f"/note-tasks/{eid}/to-note", json={"line": 2, "text": "Fly", "to_entry": 99999})
    assert refused.status_code == 404
    now = client.get(f"/entries/{eid}").json()
    assert "Fly" in now["content"]
    refused = client.post(f"/note-tasks/{eid}/to-note", json={"line": 2, "text": "Fly", "to_entry": eid})
    assert refused.status_code == 422


def test_a_sub_task_moved_out_becomes_a_task_of_its_own():
    text = "- [ ] Pack\n  - [ ] Tape\n    - [ ] Roll\n- [ ] Fly"
    block = task_lines.block(text, 1, "Tape")
    assert block == ["- [ ] Tape", "  - [ ] Roll"]
    assert task_lines.add_block("# Empty\n", block) == "# Empty\n\n- [ ] Tape\n  - [ ] Roll"


def test_a_task_carries_the_indented_words_under_it_as_its_notes():
    note = "- [ ] Paint\n  Two coats.\n  Matt.\n  - [ ] Sand\n- [ ] Sweep"
    paint, sweep = task_lines.parse(note)
    assert paint["notes"] == "Two coats.\nMatt."
    assert paint["children"][0]["notes"] == "" and sweep["notes"] == ""


def test_notes_are_written_under_the_task_and_cleared_with_nothing():
    note = "- [ ] Paint\n  old\n  - [ ] Sand\n- [ ] Sweep"
    said = task_lines.annotate(note, 0, "Paint", "Two coats.\n\n  Matt.")
    assert said == "- [ ] Paint\n  Two coats.\n    Matt.\n  - [ ] Sand\n- [ ] Sweep"
    assert task_lines.annotate(said, 0, "Paint", "") == "- [ ] Paint\n  - [ ] Sand\n- [ ] Sweep"
    for bad in ("- [ ] a box", "```"):
        with pytest.raises(ValueError):
            task_lines.annotate(note, 0, "Paint", bad)


def test_a_task_moves_with_its_notes_and_sub_tasks_among_its_siblings():
    note = "# P\n\n- [ ] a\n  words\n  - [ ] a1\n    more\n- [ ] b\n- [ ] c"
    assert task_lines.move(note, 6, "b", 2, "a") == "# P\n\n- [ ] b\n- [ ] a\n  words\n  - [ ] a1\n    more\n- [ ] c"
    assert task_lines.move(note, 2, "a", 7, "c", after=True) == "# P\n\n- [ ] b\n- [ ] c\n- [ ] a\n  words\n  - [ ] a1\n    more"
    with pytest.raises(ValueError):
        task_lines.move(note, 4, "a1", 6, "b")
    with pytest.raises(ValueError):
        task_lines.move(note, 2, "a", 4, "a1")


def test_a_new_task_and_a_delete_keep_notes_with_their_task():
    note = "- [ ] a\n  - [ ] a1\n    words\n\nAfter."
    assert task_lines.add(note, "b").startswith("- [ ] a\n  - [ ] a1\n    words\n- [ ] b\n")
    assert task_lines.add(note, "a2", (0, "a")) == "- [ ] a\n  - [ ] a1\n    words\n  - [ ] a2\n\nAfter."
    left = task_lines.remove(note, 1, "a1")
    assert left == "- [ ] a\n\nAfter."


def test_move_and_notes_through_the_routes(client):
    eid = _note(client, "- [ ] a\n- [ ] b")["id"]
    noted = client.post(f"/note-tasks/{eid}/notes", json={"line": 1, "text": "b", "notes": "why"})
    assert noted.json()["content"] == "- [ ] a\n- [ ] b\n  why"
    moved = client.post(f"/note-tasks/{eid}/move", json={"line": 1, "text": "b", "target_line": 0, "target_text": "a"})
    assert moved.json()["content"] == "- [ ] b\n  why\n- [ ] a"
    assert moved.json()["before"] == "- [ ] a\n- [ ] b\n  why"


def test_an_empty_box_is_not_a_task():
    """Audit a3: the meeting template's `- [ ] ` showed as "Untitled task"."""
    tasks = task_lines.parse("# Sync\n\n- [ ] \n- [ ] Ring Dave\n- [ ] #someday\n")
    assert [task["text"] for task in tasks] == ["Ring Dave"]


def test_a_day_in_a_tasks_words_is_its_due_day(client):
    """Audit b3: Promises read "by Friday" as due; Tasks showed no date."""
    _note(client, "# Sink\n\n- [ ] ring Dave about the sink by Friday\n- [ ] buy tiles\n- [x] call by Friday")
    tasks = client.get("/note-tasks").json()["projects"][0]["tasks"]
    #: The suite's now is Saturday 1 August 2026, so Friday is the 7th.
    assert [task.get("due_day") for task in tasks] == ["2026-08-07", None, None]


def test_parking_one_task_leaves_the_rest_of_its_note_open(client):
    """`#someday` on a box is that task's word. Read as the note's tag it parked every task in the note."""
    made = client.post("/entries", json={"content": "# Bench\n\n- [ ] Plane the top\n- [ ] Oil it", "defer_filing": True}).json()
    park = {"line": 2, "text": "Plane the top", "someday": True}
    after = client.post(f"/note-tasks/{made['id']}/someday", json=park).json()
    assert after["counts"] == {"open": 1, "done": 0, "someday": 1} and after["someday"] is False
    back = client.post(f"/note-tasks/{made['id']}/someday", json=park | {"someday": False}).json()
    assert back["counts"]["open"] == 2


def test_a_note_tagged_by_an_old_parked_task_opens_again_when_it_comes_back():
    held = tagnames.follow_words(["garden", "someday"], "- [ ] Paint it #someday", "- [ ] Paint it")
    assert held == ["garden"]
