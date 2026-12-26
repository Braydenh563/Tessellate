"""Source text: the markup and script are asserted as text, the live numbers are in the CHANGELOG line. L-ui-modernisation-605: a high priority reminder says so in words. Edit waits for hover with the snoozes since 2026-12-26 (DESIGN.md, "At rest")."""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def test_both_priorities_are_words_on_the_facts_line():
    """605 asked that high not be a colour alone; a red flag before the words and "Low priority" with a flag were two ways
    (L-ui-modernisation-6967 point 5), so both are words now, high's in the error colour."""
    js = (ROOT / "frontend" / "js" / "shell-reminders.js").read_text(encoding="utf-8")
    css = (ROOT / "frontend" / "css" / "reminders-lazy.css").read_text(encoding="utf-8")
    assert 'reminder.priority === "high" ? "High priority" : "Low priority"' in js
    assert "reminder-flag" not in js and "reminder-flag" not in css
    assert "li.priority-high .reminder-facts > .chip-priority" in css


def test_edit_waits_for_hover_with_the_snoozes_and_the_menu_never_does():
    """The rule moved (DESIGN.md, "At rest"): at rest a row is its words, its tick and its ⋯, and Edit was drawn ten times."""
    css = (ROOT / "frontend" / "css" / "reminders-lazy.css").read_text(encoding="utf-8")
    js = (ROOT / "frontend" / "js" / "shell-reminders.js").read_text(encoding="utf-8")
    assert 'button.classList.add("row-quick");' in js and 'label: "ph:pencil-simple Edit", run: edit' in js
    assert "#tab-reminders .entry-actions > :not(.menu-wrap) {" not in css
