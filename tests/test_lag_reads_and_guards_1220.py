"""Source text: these are one-line guards in scripts that need a live page; the line is the fix, so the check reads it.

Small guards from the 2026-12-19 deep audits: a forced layout read each change, a board that is gone."""

from pathlib import Path

JS = Path(__file__).resolve().parents[1] / "frontend" / "js"


def _read(name: str) -> str:
    return (JS / name).read_text(encoding="utf-8")


def test_a_settings_change_finds_its_own_toast_by_age_not_by_getanimations() -> None:
    """L-general-649: `note.getAnimations()` read the whole page's style and layout (87 to 189 ms per change)."""
    body = _read("settings-data.js")
    assert "getAnimations" not in body.split("settingFresh.last.timer = setTimeout", 1)[1][:400]
    assert "Date.now() - (note.toastAt || 0) < 700" in body


def test_the_skeleton_memory_reads_in_an_idle_moment() -> None:
    """L-general-652: the 80 ms timer forced 227 ms of layout at 4x while Settings opened."""
    body = _read("notes-list-load.js")
    assert "requestIdleCallback(() => skeletonRemember(container), { timeout: 1500 })" in body


def test_choosing_a_tool_with_no_board_on_screen_does_not_throw() -> None:
    """L-ui-modernisation-501: `boardEl()` is null once the board is gone; six page errors at whiteboard-render.js:430."""
    body = _read("whiteboard-render.js")
    fn = body[body.index("function updateWbCursor()"):][:600]
    assert "boardEl()?.setAttribute" in fn and "boardEl().setAttribute" not in fn


def test_escape_ends_a_divider_drag_and_goes_no_further() -> None:
    """L-ui-modernisation-502: the shared drag ended on Escape but let it on, closing the ER builder underneath. The
    blur, release, cancel and lost-capture ends were already in `trackSeparatorValue.drag` (INBOX 1921, 1922)."""
    body = _read("sidebar-resize.js")
    drag = body[body.index("trackSeparatorValue.drag = (move, after, event)"):][:1800]
    esc = drag[drag.index("const esc"):][:260]
    assert "e.stopPropagation();" in esc and "end();" in esc
    for end in ('"pointerup"', '"pointercancel"', '"blur"', "lostpointercapture"):
        assert end in drag


def test_the_lock_form_sends_one_request_at_a_time():
    """L-general-656: Click, Enter, click sent three /auth/unlock requests."""
    src = _read("settings-wiring.js")
    head = src[src.index("async function submitLockForm()"):][:400]
    assert "if (submitLockForm.busy) return;" in head
    assert "finally" in head and "submitLockForm.busy = false" in head


def test_the_password_rule_is_said_one_way_on_the_lock_screen() -> None:
    """L-ui-modernisation-494: the setup note said "At least eight characters" and the error "Use at least 8 characters."."""
    page = (JS.parent / "index.html").read_text(encoding="utf-8")
    assert "Use at least {password_min} characters. Forgotten" in page and "At least eight" not in page
    assert "lockFail(`Use at least ${prefs.limits.password_min} characters.`)" in _read("settings-wiring.js")


def test_ticking_a_reminder_offers_undo_in_a_toast() -> None:
    """L-general-659: a tick was undoable only by the hidden Ctrl+Z; snooze and a repeating tick had a toast."""
    body = _read("shell-reminders.js")
    fn = body[body.index("async function reminderPutUndoably"):][:900]
    assert "offerUndo(label, message, undo, redo)" in fn
    assert 'voiceLine("done", "Reminder done")' in _read("reminder-edit.js")
