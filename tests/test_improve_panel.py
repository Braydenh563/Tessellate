"""Source text: the panel's marks, versions and Ctrl+Z are browser gestures with no node harness here.

The Improve writing panel (owner, 2026-12-22: "I have to write something to
improve it and I cant edit it in the popup panel or undo or suggest changes").

What the page promises before a model or a browser is asked; the behaviour is
driven in the running app."""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
JS = (ROOT / "frontend" / "js" / "improve-panel.js").read_text(encoding="utf-8")
HTML = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
PANEL = HTML[HTML.index('<div id="improve-overlay"') : HTML.index("<!-- Quick sketch: the host the pad builds")]


def _function(name: str, code: str = JS) -> str:
    start = re.search(rf"function {name}\(", code).start()
    return code[start : code.index("\n  }\n" if code is JS else "\n}\n", start)]


def test_both_texts_are_fields_and_the_lock_empties_them():
    for name in ("improve-original", "improve-result"):
        assert re.search(rf'<textarea id="{name}"[^>]*data-holds-notebook', PANEL), name
    for name in ("improve-custom-input", "improve-ask"):
        field = re.search(rf'<textarea rows="1" id="{name}"[^>]*>', PANEL, re.S).group(0)
        assert "data-holds-notebook" in field and 'maxlength="200"' in field, name


def test_it_opens_on_an_empty_note():
    opening = _function("openImprove")
    #: The one way out is a panel that is up already, with work in it.
    opening = opening[opening.index("improveRange(") :]
    assert "return" not in opening, "nothing in the note is a reason not to open"
    assert "toast(" not in opening


def test_a_mode_that_needs_a_model_says_so_before_start():
    sync = _function("improveSync")
    assert "aiIsOff(true)" in sync and "isPrivate()" in sync
    assert 'id="improve-need"' in PANEL and 'id="improve-need-setup"' in PANEL
    modes = re.findall(r'name="improve-mode" value="(\w+)"', PANEL)
    needing = re.findall(r"(\w+): \"\w+ needs a model", JS)
    from tessellate.entry import assist

    assert set(modes) - set(needing) == set(assist.RULE_MODES), "the panel and the route agree on what needs a model"


def test_only_a_models_words_are_called_an_ai_suggestion():
    assert 'now.ai ? "AI suggestion" : "Suggestion"' in JS
    assert 'body.by === "composer"' in JS
    assert "AI suggestion" not in PANEL


def test_private_words_are_sent_as_private():
    assert "private: isPrivate()" in _function("improveRequest")
    assert 'improve.host?.dataset.private === "1"' in _function("isPrivate")


def test_a_note_that_changed_is_never_written_over():
    applying = _function("applyImprove")
    guard = applying.index("if (changed && !below) return")
    assert guard < applying.index("editorPutUndoable(")
    assert ".value =" not in applying, "a field written by .value loses its own undo"
    assert applying.index("mountNoteSurfaceNow(host)") < guard


def test_closing_asks_only_over_unused_work():
    closing = _function("closeImprove")
    assert "confirmDialog(" in closing and "unapplied" in closing
    assert "improve.run?.abort()" in closing


def test_the_shared_undo_leaves_newer_words_alone():
    editor = (ROOT / "frontend" / "js" / "editor.js").read_text(encoding="utf-8")
    put = _function("editorPutUndoable", editor)
    assert 'execCommand("insertText"' in put and "offerUndo(" in put
    assert "nothing was undone" in put


def test_opening_it_again_never_drops_unapplied_work():
    """Pressed while it was minimised, the panel reset itself behind the pill and a hand-edited suggestion was lost."""
    body = _function("openImprove")
    assert '"panel-open"' in body and "improve.host === host" in body
    assert body.index("await closeImprove()") < body.index("improve = {")


def test_escape_leaves_a_minimised_window_alone():
    code = (ROOT / "frontend" / "js" / "settings-wiring.js").read_text(encoding="utf-8")
    assert ':not(.hidden, [data-panel-min])' in code
    assert 'e.key === "Escape" && inFront("improve-overlay")' in code


def test_a_removed_word_is_struck_not_only_red():
    css = (ROOT / "frontend" / "css" / "library-lazy.css").read_text(encoding="utf-8")
    assert ".doc-diff-flow del.diff-removed {\n  text-decoration: line-through;" in css
