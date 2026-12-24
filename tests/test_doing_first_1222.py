"""Tasks, lists, goals and reminders do what a new person tries first (audit2 b-gap2, L-general-4671..4695).
Client behaviour with no route, so these read the shipped source; each was driven in the app as well."""

from __future__ import annotations

from tests._app_js import frontend_text


def test_a_day_with_no_time_is_saved_at_the_default_and_marked():
    quick = frontend_text("quickadd.js")
    assert "function qaAssume(" in quick and "/adapt/reminder-hours" in quick
    assert "qaHold" not in quick and "What time on" not in quick and "Left out “" not in quick
    assert quick.count("qaAssume(") >= 4  # the box, the form, the palette
    assert "Time assumed" in frontend_text("shell-reminders.js")


def test_the_home_widget_ticks_a_reminder_with_the_lists_own_check():
    assert "loadReminders.tick(" in frontend_text("dashboard-cards.js")
    assert "loadReminders.tick = " in frontend_text("shell-reminders.js")


def test_pasted_lines_are_one_item_each():
    assert "onLines" in frontend_text("list-kit.js")
    for view in ("tasks-view.js", "goals-view.js"):
        assert "onLines:" in frontend_text(view) and "offerUndo" in frontend_text(view)


def test_a_task_row_answers_a_right_click():
    assert '".task-row",' in frontend_text("navigation.js")


def test_tasks_goal_lines_and_reminders_select_several():
    kit = frontend_text("row-select.js")
    for part in ("library-contextbar selectbar", "offerUndo(", "ph:check Done", "Move", "ph:trash Delete", "shiftKey"):
        assert part in kit
    for view in ("tasks-view.js", "goals-view.js", "shell-reminders.js"):
        assert "row-select.js" in frontend_text(view) or "row-select.js" in frontend_text("app.js")


def test_the_tasks_list_is_searched_and_sorted():
    view = frontend_text("tasks-view.js")
    assert '"tasks-find"' in view and '"tasks-sort"' in view


def test_double_click_edits_a_reminder():
    assert 'addEventListener("dblclick"' in frontend_text("shell-reminders.js")


def test_a_lines_words_edit_and_only_the_box_ticks():
    goals = frontend_text("goals-view.js")
    assert "text.htmlFor" not in goals and "function renameItem(" in goals


def test_the_bells_came_due_row_snoozes():
    assert "Snooze ${minutes} min" in frontend_text("notifications.js")


def test_moved_tasks_undo_reads_the_target_note_as_the_route_answers_it() -> None:
    """`/to-note` answers `to: {entry_id, before, content}`; reading it any other way
    stopped a move of several tasks half way with no Undo (driven in the app)."""
    assert "note(saved.to, saved.to.entry_id)" in frontend_text("row-select.js")
