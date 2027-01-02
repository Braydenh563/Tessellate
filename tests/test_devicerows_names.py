"""Source text: the chat button's names are markup the browser reads as written; the rest runs the functions in node.

What a screen reader is told: rows L-chat-7840, L-world-class-7840 and 7841."""

import re
from pathlib import Path

from tests._js_run import function, run

SURFACES = Path(__file__).resolve().parents[1] / "frontend" / "surfaces"


def test_the_chat_name_button_is_not_named_like_new_chat():
    """Source text: the names are markup, read by the browser as written (measured in Chromium)."""
    html = (SURFACES / "chat.html").read_text(encoding="utf-8")
    button = re.search(r'<button[^>]*id="chat-title"[^>]*>', html).group(0)
    assert 'aria-labelledby="chat-title chat-title-hint"' in button, "the name, then what pressing it does"
    assert '<span id="chat-title-hint" hidden>(rename)</span>' in html
    assert 'class="chat-title-line" aria-labelledby="chat-title"' in html, "the heading keeps the chat's name alone"


def _announce(reminders: str) -> list:
    stands = """
      const said = []; const toastName = (t) => t; const reminderFilter = "all"; let dueNote = null;
      const showReminderNotification = async () => {}; const reminderBrief = async () => null;
      const toastAction = (message) => said.push(message);
      const document = { getElementById: () => ({ classList: { contains: () => true } }) };
    """
    return run(function("reminder-notify.js", "announceReminders"), stands, f"await announceReminders({reminders}); return said;")


def test_a_due_reminders_toast_says_it_is_one():
    assert _announce('[{id: 1, text: "Call the dentist"}]') == ["Reminder: Call the dentist"]
    assert _announce('[{id: "e1", early: true, text: "Standup, in 10 minutes"}]') == ["Reminder: Standup, in 10 minutes"]
    assert _announce('[{id: 1, text: "a"}, {id: 2, text: "b"}]') == ["2 reminders are due"], "several already say so"


def test_a_toasts_buttons_are_not_announced_with_its_words():
    """The toast is added to a polite region: its buttons are switched off in it, so their labels are not read as its words."""
    stands = """
      const make = () => ({ attrs: {}, setAttribute(k, v) { this.attrs[k] = v; }, append() {}, addEventListener() {} });
      const document = { createElement: make }; const setLabel = () => {}; const clearTimeout_ = 0;
    """
    source = function("status.js", "toastActions") + "\n" + function("status.js", "toastCloseButton")
    assert run(source, stands, "return [toastActions().attrs['aria-live'], toastCloseButton({}, 0).attrs['aria-live']];") == ["off", "off"]


def test_a_note_cards_list_item_is_named_by_its_title_or_first_line():
    stands = """
      const stripFrontmatter = (c) => c.replace(/^---[\\s\\S]*?---\\n/, "");
      const noteLabel = (e, n) => e.content.replace(/^#+ /, "").slice(0, n);
      const stripMarkdownPreview = (t) => t;
    """
    source = function("entry-card.js", "rowName")
    said = run(source, stands, 'return [rowName({title: "Sourdough log", content: "# Sourdough log\\n\\nFed"}), '
               'rowName({content: "\\n\\nRing the plumber\\nabout the tap"}), rowName({content: "---\\na: 1\\n---\\nBody"})];')
    assert said == ["Sourdough log", "Ring the plumber", "Body"]
    assert 'li.setAttribute("aria-label", rowName(entry))' in function("entry-card.js", "entryItem")
