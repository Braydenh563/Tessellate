"""UX audit 1018 (uxfix2): source-level guards for the six findings."""
from tests._app_js import frontend_text
from pathlib import Path
from tests._app_js import index_html_text

ROOT = Path(__file__).resolve().parent.parent
INDEX = index_html_text()
MAP_JS = frontend_text("whiteboard-map.js")


def test_empty_map_shows_one_empty_state():
    # Zero nodes: the empty card only. The template strip waits for the root.
    assert "index.nodes.length !== 1" in MAP_JS
    assert "Start it again with one topic" not in INDEX
    assert "Add one topic, then press Tab for a branch." in INDEX


def test_boards_picker_drops_default_row_while_gallery_counts_none():
    wb = frontend_text("whiteboard.js") + (ROOT / "frontend/js/boards-gallery.js").read_text()  # the gallery split out (INBOX 1772)
    assert "audit 1018, item 11" in wb
    assert "onCanvas" in wb


PALETTE = (ROOT / "frontend/js/app-palette.js").read_text()


def test_palette_offers_three_matching_notes_after_commands():
    # The rows moved to palette-objects.js (L-general-177); the count stays three.
    assert "PALETTE_NOTE_ROWS = 3" in (ROOT / "frontend/js/palette-objects.js").read_text()
    # Commands first, then the notes, then the hand-off row; a typed sentence
    # (more than two words) leads with the notes instead, and the notes are
    # never in both places (`sentence ? noteRows : []` before, `[] : noteRows` after).
    assert "...(sentence ? noteRows : []), ...shownCommands, ...(sentence ? [] : noteRows), ...paletteOpenInChatRow(typed), handoff" in PALETTE  # L-chat-858: Open in chat sits just above the hand-off row
    # L-general-177: the box asks every kind, so no `kind=note` narrows the request.
    assert "&limit=${PALETTE_NOTE_ASK}" in PALETTE and "kind=note&limit=${PALETTE_NOTE_ASK}" not in PALETTE


def test_palette_focuses_before_it_draws_the_catalogue():
    body = PALETTE.split("async function openPalette(opts)")[1].split("function closePalette")[0]
    assert body.index('$("palette-input").focus()') < body.index("renderPalette($(\"palette-input\").value)")
    assert "requestAnimationFrame" not in body
    # A late usage answer must not draw 108 rows into a closed palette.
    assert 'classList.contains("hidden")) return;' in body and 'renderPalette("", next)' in body


def test_system_log_lines_do_not_count_as_unread():
    status = (ROOT / "frontend/js/status.js").read_text()
    assert 'NOTIFICATION_LOG_KINDS = new Set(["task", "job"])' in status
    body = status.split("function isNotificationUnread")[1].split("}\n")[0]
    # A hand-set unread flag still wins; the log kinds only skip the watermark.
    assert body.index("forced.has") < body.index("NOTIFICATION_LOG_KINDS")


def test_more_carries_the_reminders_due_count():
    shell = (ROOT / "frontend/js/phone-shell.js").read_text()
    rem = (ROOT / "frontend/js/shell-reminders.js").read_text()
    assert "const shown = due || runs;" in shell
    assert "function phoneMoreDueCount" in shell
    # The reminders fetch repaints More, or the badge would wait for a run.
    assert "  syncPhoneMoreRuns();" in rem


def test_palette_note_rows_are_lexical_only():
    assert "words.every((w) => text.includes(w))" in PALETTE


def test_redo_waits_for_an_undo_still_settling():
    status = (ROOT / "frontend/js/status.js").read_text()
    assert "historyQueue.step.then(performUndoNow" in status
    assert "historyQueue.step.then(performRedoNow" in status
