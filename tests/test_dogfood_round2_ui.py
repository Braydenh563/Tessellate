"""Blind-test round 2 (dog2-1025): UI fixes the suite can only pin by source.

Each check names the finding it guards; the measured behaviour was driven in
Chromium (numbers in the commit).
"""

from __future__ import annotations

from pathlib import Path
from tests._app_js import documents_text, with_pieces
from tests._app_js import frontend_text

JS = Path(__file__).resolve().parent.parent / "frontend" / "js"


def test_month_calendar_scrolls_today_into_view():
    # 5: a 6-row month is 729px in a 579px pane at 1280x800; today's row was clipped.
    src = (JS / "timeline-calendar.js").read_text()
    assert "timelineCalShowToday" in src
    assert 'span === "month" && timelineCal.painted !== drawn' in src


def test_reminder_rows_show_the_day_and_the_relative_time():
    # 8: "in 5 days" alone said nothing about which day.
    src = (JS / "shell-reminders.js").read_text()
    row = src.split("due.textContent")[1][:300]
    #: The day is `reminderDueText`'s, the one reminder date format (L-ui-modernisation-361).
    assert "reminderDueText(reminder.due_at)" in row and "relativeWhen(reminder.due_at)" in row
    assert 'weekday: "short"' in src.split("function reminderDueText")[1][:300]


def test_a_title_ending_in_due_keeps_its_day_word():
    from datetime import datetime

    from tessellate.ai.recognise_reminders import parse_reminder_text

    now = datetime(2026, 10, 25, 12, 0)
    assert parse_reminder_text("Essay due friday 5pm", now)["text"] == "Essay due Friday"
    assert parse_reminder_text("Essay due tomorrow at 5pm", now)["text"] == "Essay due Tomorrow"
    assert parse_reminder_text("Essay due 5pm", now)["text"] == "Essay due"
    assert parse_reminder_text("buy milk friday 5pm", now)["text"] == "Buy milk"


def test_quick_add_holds_a_day_that_asked_its_time():
    # 7: "exam 12 dec" asks the time (decision 50: ask, never guess). The next
    # phrase either answers it or is told what was left out.
    src = (JS / "quickadd.js").read_text()
    assert "function qaHold" in src and "function qaResume" in src
    assert "Left out “" in src
    assert "09:00" not in src.split("function qaHold")[1].split("function quickAddClear")[0]
    assert "reminder.duplicate" in src


def test_create_with_an_empty_title_is_answered_and_the_h1_is_not_doubled():
    # 15: promptDialog's Create closed silently on an empty name, and a new
    # document began with a "# Title" line under its own title field.
    app = (JS / "dialogs.js").read_text()
    dialog = app[app.index("function promptDialog"):]
    dialog = dialog[: dialog.index("\n}\n")]
    #: Save and Enter share one `accept`, which validates before it closes (L-general-135).
    #: Checked, not reported: the refusal is said on the page, not in a bubble (L-world-class-948).
    assert "if (input.checkValidity()) close(text);" in dialog and "else promptDialog.says(input);" in dialog
    assert "accept();" in dialog and "smallButton(confirmLabel, confirmLabel, accept," in dialog
    assert "required = true" in with_pieces("capture-ask.js")
    for name in ("capture-ask.js", "editor.js"):
        assert "content: `# ${" not in frontend_text(name).split("apiJson(\"/documents\"")[1][:200]
    assert "A blank line is inside nothing" in documents_text()


def test_a_leading_hash_is_not_part_of_a_tag():
    # 16: "#biology" was stored as "##biology" once the UI added its own mark.
    from tessellate.entry.tagnames import normalise_tags

    assert normalise_tags(["#biology", "##Chem", "  # spaced", "#", "Biology"]) == ["biology", "Chem", "spaced"]


def test_chat_with_no_model_does_not_name_one_or_send_you_to_notes_ask():
    # 17: "Inherited: llama3.2 (not connected)" and "Try in Notes, Ask:".
    # The label moved to "Default (off)" with audit 1030 Y18 (the banner beside
    # it says no model is connected), then to "Model: off" (lane CB: the owner
    # could not tell what "Default (off)" was); still no model named.
    assert '"Model: off"' in (JS / "ai-tools.js").read_text()
    assert "(not connected)`" not in (JS / "ai-tools.js").read_text()
    #: L-chat-773: Chat answers with no model (decision 75), so its starters are asked in Chat, never "Try in Ask:".
    assert '"Try in Ask:"' not in (JS / "sheets-selects.js").read_text()


def test_settings_search_opens_the_first_match():
    # 18: "phone" listed results while the pane stayed on Models.
    src = (JS / "settings.js").read_text() + (JS / "settings-pane-tools.js").read_text()
    # The first row of the list already drawn, not a second search (L-world-class-359: 24 of 60 ms of a key at 4x).
    assert "renderSettingResults.found[0]?.section" in src
    assert "findSettings(query, 1)" not in src
    assert "renderSettingResults.found = found;" in (JS / "settings-find.js").read_text()


def test_chat_hint_is_left_off_a_one_row_box_in_a_narrow_window():
    # 20: at 700px "Press / for blocks and commands." was cut to "Press / for bl".
    # 2026-12-13: the rule moved from a window width (800) to the box's own measured width, because
    # the chat column is narrower than the window whenever a side panel is open (the dock's
    # placeholder was cut mid-word at a 900px window). Same intent: the hint is whole or absent.
    js = frontend_text("editor.js")
    assert "tall || fits(joined)" in js  # fits() took the text to measure when the popup agent got a shorter prompt (2026-12-21); same intent
    assert "innerWidth < 800" not in js


def test_a_formatting_toolbar_is_one_tab_stop():
    # 21: Tab from the note title walked every toolbar button before the editor.
    #: INBOX 1722: the function moved to documents-mermaid.js so the diagram builder opens without the Library bundle.
    assert "function wireToolbarRoving" in (JS / "documents-mermaid.js").read_text()
    src = documents_text()
    assert "wireToolbarRoving(bar);" in src.split("function wireMarkdownToolbar")[1][:400]


def test_note_cards_show_list_markers_as_bullets_not_dashes():
    # 9: "- item" lines showed as raw text in the notes list.
    assert '"$1•"' in ((JS / "note-cards.js").read_text() + (JS / "entry-card.js").read_text())


def test_the_toolbar_arrow_keys_are_written_down_in_help_and_both_shortcut_lists():
    # 21: Left and Right move inside a toolbar; the Guide and both key lists say so.
    from tessellate.ai import help_chat

    sheet = (JS / "shortcut-fixed.js").read_text(encoding="utf-8")  # one table, drawn in both lists
    assert sheet.count("Move between a formatting toolbar's buttons") == 1
    body = " ".join(topic.get("body", "") for topic in help_chat.HELP_TOPICS)
    assert "A formatting toolbar, here or in a document, is one Tab stop" in body and "Left and Right move between its buttons" in body


def test_a_month_taller_than_its_pane_fades_its_bottom_edge():
    # 5: at 1280x800 the last week row sat below the fold with no hint
    # (measured: scrollHeight 729 over clientHeight 579; the mask is on at scrollTop 0, off at 150).
    src = (JS / "timeline-calendar.js").read_text()
    assert "timelineCalMoreHint(box);" in src.split("timelineCal.painted = drawn;")[1][:80]
    css = (JS.parent / "css" / "timeline-calendar-lazy.css").read_text()
    assert ".timeline-scroll.is-more-below:has(.timeline-cal-month) {" in css and "mask-image" in css
