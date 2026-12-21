"""Source text: the markup and script are asserted as text, the live numbers are in the CHANGELOG line. L-ui-modernisation-605: a high priority reminder shows a flag as well as its edge, and Edit is always drawn (only the snoozes wait for hover)."""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def test_a_high_priority_row_carries_a_flag_next_to_its_hidden_words():
    js = (ROOT / "frontend" / "js" / "shell-reminders.js").read_text(encoding="utf-8")
    assert 'className: "ph ph-flag reminder-flag", ariaHidden: "true"' in js
    assert 'textContent: "High priority. "' in js and "text.prepend(Object.assign(" in js


def test_only_the_snoozes_wait_for_hover_and_edit_stays_drawn():
    css = (ROOT / "frontend" / "css" / "03-dashboard-widgets.css").read_text(encoding="utf-8")
    assert "#tab-reminders .entry-actions > button:not(:last-of-type) {\n  opacity: 0;" in css
    assert "#tab-reminders .entry-actions > :not(.menu-wrap) {" not in css
