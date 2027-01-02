"""Source text: a field's size and its keys are the browser's (`field-sizing`), measured in the running app at 1280 and 390
in both looks; here is what a later edit would lose without a sound.

Fields people write a sentence in show the whole sentence.

The owner, 2026-12-27: "in these text boxes, what if they need to be multiline or larger amounts of text are entered?"
They were one-line `<input>`s: a 600 character question was 255px of itself. `textarea.sentence` is one line at rest and
grows with its words; to the keyboard it stays the field it was (settings-panes.js).
"""

import re
from pathlib import Path

import pytest

from tests._app_js import app_js_text

FRONTEND = Path(__file__).resolve().parents[1] / "frontend"
PAGES = "\n".join(p.read_text(encoding="utf-8") for p in [FRONTEND / "index.html", *sorted((FRONTEND / "surfaces").glob("*.html"))])
JS = app_js_text()

#: id -> may it hold more than one line of its own.
FIELDS = {
    "question": True, "help-chat-input": True, "doc-assist-question": True, "bookmark-note-input": True,
    "entry-title": False, "draft-instruction": False, "improve-custom-input": False, "improve-ask": False,
    "doc-ai-instruction": False, "memory-new": False, "persona-words": False, "skill-description": False,
    "template-description": False,
}


@pytest.mark.parametrize("name", FIELDS)
def test_the_field_grows(name):
    tag = re.search(rf'<(\w+)\b[^>]*\bid="{name}"[^>]*>', PAGES)
    assert tag and tag[1] == "textarea" and 'rows="1"' in tag[0], tag and tag[0]
    assert re.search(r'class="[^"]*\bsentence\b', tag[0]), tag[0]
    assert ("data-lines" in tag[0]) == FIELDS[name], "a title, a rule and a description are one line; a question need not be"


def test_every_such_field_has_one_row_so_its_rules_reach_it():
    for tag in re.findall(r"<textarea\b[^>]*\bsentence\b[^>]*>", PAGES):
        assert 'rows="1"' in tag, tag
    built = [line for path in sorted((FRONTEND / "js").glob("*.js"))
             for line in path.read_text(encoding="utf-8").splitlines() if re.search(r'textarea".*\bsentence"', line)]
    assert len(built) >= 6
    for line in built:
        assert "rows: 1" in line, line


def test_the_box_grows_scrolls_and_never_shows_a_drag_corner():
    css = (FRONTEND / "css" / "01-forms-settings.css").read_text(encoding="utf-8")
    rule = css[css.index('textarea.sentence[rows="1"] {') :].split("}", 1)[0]
    for line in ("field-sizing: content;", "max-height: 14rem;", "overflow-y: auto;", "resize: none;", "min-height: var(--control-h);"):
        assert line in rule, line


def test_enter_does_what_the_field_does_and_shift_enter_is_a_line():
    keys = (FRONTEND / "js" / "sentence-field.js").read_text(encoding="utf-8")
    assert "event.shiftKey" in keys and '"lines" in event.target.dataset' in keys
    assert "requestSubmit()" in keys and "[type=submit]:disabled" in keys and "isComposing" in keys
    assert 'execCommand("insertText"' in keys, "a pasted line break becomes a space and Ctrl+Z still takes it back"


def test_the_keys_are_there_before_the_first_word_is():
    ahead = (FRONTEND / "js" / "page-ahead.js").read_text(encoding="utf-8")
    assert 'lazyScript?.("/js/sentence-field.js")' in ahead
