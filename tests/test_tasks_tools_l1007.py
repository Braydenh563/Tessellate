"""`list_tasks` and `edit_tasks` (L-general-1007): the Tasks tab's checklist lines, for Atlas and MCP clients."""

from __future__ import annotations

from tessellate.ai import tools
from tessellate.entry import manager, manager_text

TRIP = "# Trip\n- [ ] book flights\n- [ ] pack\n  - [ ] passport\n- [x] pay deposit\n"


def note(session, content, **kw):
    entry = manager.create_entry(session, content, **kw)
    session.commit()
    return entry


def run(session, name, **args):
    return tools.execute_tool(session, name, args)


def text_of(session, entry):
    session.refresh(entry)
    return manager_text.readable_content(entry)


def test_list_tasks_says_the_open_ones_by_note_and_leaves_private_notes_out(app_state, session):
    trip = note(session, TRIP)
    private = note(session, "# Diary\n- [ ] never listed")
    private.is_private = True
    session.commit()
    result = run(session, "list_tasks")
    titles = {n["note_id"]: n for n in result["tasks"]}
    assert trip.id in titles and private.id not in titles
    assert [t["text"] for t in titles[trip.id]["tasks"]] == ["book flights", "pack", "passport"]
    assert run(session, "list_tasks", status="done")["tasks"][0]["tasks"][0]["text"] == "pay deposit"


def test_tick_untick_park_and_add_edit_the_note_and_carry_an_undo(app_state, session):
    trip = note(session, TRIP)
    ticked = run(session, "edit_tasks", action="tick", note_id=trip.id, task="book flights")
    assert "error" not in ticked, ticked
    assert "- [x] book flights" in text_of(session, trip) and ticked["undo"]
    run(session, "edit_tasks", action="untick", note_id=trip.id, task="book flights")
    assert "- [ ] book flights" in text_of(session, trip)
    run(session, "edit_tasks", action="park", note_id=trip.id, task="pack")
    assert "- [ ] pack #someday" in text_of(session, trip)
    run(session, "edit_tasks", action="unpark", note_id=trip.id, task="pack")
    assert "#someday" not in text_of(session, trip)
    run(session, "edit_tasks", action="add", note_id=trip.id, text="buy sunscreen", under="pack")
    lines = text_of(session, trip).split("\n")
    assert lines.index("- [ ] pack") < lines.index("  - [ ] buy sunscreen") < lines.index("- [x] pay deposit")


def test_a_task_that_is_not_there_or_is_two_is_an_error_that_changes_nothing(app_state, session):
    trip = note(session, "- [ ] call mum\n- [ ] call dad\n")
    before = text_of(session, trip)
    one = run(session, "edit_tasks", action="tick", note_id=trip.id, task="call")
    assert "2 tasks match" in one["error"], one
    none = run(session, "edit_tasks", action="tick", note_id=trip.id, task="water plants")
    assert "No task" in none["error"], none
    same = run(session, "edit_tasks", action="untick", note_id=trip.id, task="call mum")
    assert "already" in same["error"], same
    assert text_of(session, trip) == before


def test_a_private_note_a_board_and_a_missing_note_are_refused(app_state, session):
    private = note(session, "- [ ] secret")
    private.is_private = True
    session.commit()
    for note_id in (private.id, 999_999):
        assert "error" in run(session, "edit_tasks", action="tick", note_id=note_id, task="secret")
        assert "error" in run(session, "list_tasks", note_id=note_id)


def test_ticking_completes_the_reminder_worded_as_the_task(app_state, session):
    trip = note(session, "- [ ] book flights\n")
    made = run(session, "set_reminder", text="book flights", when="tomorrow", note_id=trip.id)
    assert "error" not in made, made
    run(session, "edit_tasks", action="tick", note_id=trip.id, task="book flights")
    from tessellate.repo import reminders

    assert not reminders.open_on_notes(session, [trip.id])


def test_the_tools_are_cue_offered_and_the_write_asks_first(app_state):
    from tessellate.ai.tools import tool_sets

    assert "edit_tasks" in tool_sets.WRITE_TOOLS and "edit_tasks" in tool_sets.CHANGE_TOOLS
    assert tools.TOOLS["edit_tasks"].skill_only and tools.TOOLS["list_tasks"].skill_only
    assert "list_tasks" not in {t["function"]["name"] for t in tools.ollama_tools()}


def test_edit_tasks_renames_prioritises_and_deletes(app_state, session):
    trip = note(session, TRIP)
    run(session, "edit_tasks", action="priority", note_id=trip.id, task="book flights", priority="high")
    assert "- [ ] book flights !high\n" in text_of(session, trip)
    run(session, "edit_tasks", action="rename", note_id=trip.id, task="book flights", text="book trains")
    assert "- [ ] book trains !high\n" in text_of(session, trip)
    run(session, "edit_tasks", action="priority", note_id=trip.id, task="trains", priority="normal")
    assert "- [ ] book trains\n" in text_of(session, trip)
    gone = run(session, "edit_tasks", action="delete", note_id=trip.id, task="pack")
    assert "error" not in gone
    assert "pack" not in text_of(session, trip) and "passport" not in text_of(session, trip)


def test_edit_tasks_refuses_a_bad_priority_and_an_empty_rename(app_state, session):
    trip = note(session, TRIP)
    assert "error" in run(session, "edit_tasks", action="priority", note_id=trip.id, task="pack", priority="urgent")
    assert "error" in run(session, "edit_tasks", action="priority", note_id=trip.id, task="pack")
    assert "error" in run(session, "edit_tasks", action="rename", note_id=trip.id, task="pack", text="  ")


def test_a_tick_by_atlas_takes_the_jobs_promise_and_reminder_and_undo_opens_all(app_state, session, client):
    """The same tick as the app's own (`one_tick.mark`): only a reminder in the very same words followed before (L-chat-7963)."""
    from tessellate.ai import commands, promises
    from tessellate.core.database import Reminder

    trip = note(session, "I promised Lena I'd return the ladder.\n\n- [ ] return the ladder to Lena")
    client.post("/reminders", json={"text": "return ladder to Lena", "due_at": "2099-01-04T09:00:00", "entry_id": trip.id})

    def state():
        session.expire_all()
        return [p.closed for p in promises.ledger(session).promises], [r.done for r in session.query(Reminder)], "- [x]" in text_of(session, trip)

    ticked = run(session, "edit_tasks", action="tick", note_id=trip.id, task="return the ladder to Lena")
    assert state() == ([True], [True], True)
    undo = ticked["undo"]
    assert commands.run(session, [{"name": undo["tool"], "arguments": undo["arguments"]}])["ok"]
    assert state() == ([False], [False], False)
