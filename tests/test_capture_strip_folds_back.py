"""Source text: the capture strip folds back from its own caret, not an empty grey bar (owner, 2026-12-01).

Capture's formatting strip (`#note-toolbar`) opened and could not be folded
again (its caret was `display: none` for every note strip, and the applier
never folded a note strip), and folded it was a filled bar holding one word
and the view buttons. The edit form's clone keeps INBOX 616's never-folds.

Reads source text because the strip and its caret are built in browser script and CSS that no unit route renders.
"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TB = (ROOT / "frontend/js/documents-toolbar.js").read_text(encoding="utf-8")
NL = (ROOT / "frontend/js/notes-list.js").read_text(encoding="utf-8")
CSS = (ROOT / "frontend/css/05-sidebars-themes.css").read_text(encoding="utf-8")


def test_only_the_edit_forms_strip_keeps_open():
    assert 'bar.classList.contains("note-toolbar") && bar.id !== "note-toolbar"' in TB
    assert 'bar.classList.toggle("is-collapsed", collapsed && !keepsOpen)' in TB


def test_caret_hidden_only_on_the_edit_forms_strip():
    assert ".note-toolbar:not(#note-toolbar) .doc-toolbar-collapse" in CSS
    assert not re.search(r"\.note-toolbar \.doc-toolbar-collapse\b", CSS)


def test_folded_capture_strip_has_no_fill():
    rule = re.search(r"#note-toolbar\.is-collapsed\s*\{([^}]*)\}", CSS)
    assert rule and "background: none" in rule.group(1)


def test_press_on_the_word_opens_it_and_ignores_a_detached_icon():
    assert "setDocToolbarCollapsed(false)" in NL
    # a pressed button's icon is replaced, so `closest` cannot see its button
    assert 'event.composedPath().some((node) => node.matches?.("button, select, .seg"))' in NL
