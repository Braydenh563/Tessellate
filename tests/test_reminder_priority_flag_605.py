"""Source text: the markup and script are asserted as text, the live numbers are in the CHANGELOG line. L-ui-modernisation-605: a high priority reminder shows a flag as well as its edge. Edit waits for hover with the snoozes since 2026-12-26 (DESIGN.md, "At rest")."""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def test_a_high_priority_row_carries_a_flag_next_to_its_hidden_words():
    js = (ROOT / "frontend" / "js" / "shell-reminders.js").read_text(encoding="utf-8")
    assert 'className: "ph ph-flag reminder-flag", ariaHidden: "true"' in js
    assert 'textContent: "High priority. "' in js and "text.prepend(Object.assign(" in js


def test_edit_waits_for_hover_with_the_snoozes_and_the_menu_never_does():
    """The rule moved (DESIGN.md, "At rest"): at rest a row is its words, its tick and its ⋯, and Edit was drawn ten times."""
    css = (ROOT / "frontend" / "css" / "reminders-lazy.css").read_text(encoding="utf-8")
    js = (ROOT / "frontend" / "js" / "shell-reminders.js").read_text(encoding="utf-8")
    assert 'button.classList.add("row-quick");' in js and 'label: "ph:pencil-simple Edit", run: edit' in js
    assert "#tab-reminders .entry-actions > :not(.menu-wrap) {" not in css
