"""A Clear control on the boxes people type into (INBOX 466).

Capture (the note, its title and tags, staged files), Quick note, Ask, Chat's
composer and the popup agent's box each carry a quiet icon button, shown only
while the box holds something, whose Undo puts the words back. The logic is a
lazy piece (the boot scripts are at their gzip cap); the buttons are markup.
"""

from __future__ import annotations

import re
from pathlib import Path
from tests._app_js import index_html_text, lazy_modules_source

ROOT = Path(__file__).resolve().parent.parent
HTML = index_html_text()
JS = (ROOT / "frontend" / "js" / "field-clear.js").read_text(encoding="utf-8")
APP = (ROOT / "frontend" / "js" / "app.js").read_text(encoding="utf-8")

BUTTONS = {
    "capture-clear": "entry-content",
    "quick-note-clear": "quick-note-text",
    "ask-clear": "question",
    "chat-clear": "chat-input",
    "command-palette-clear": "command-palette-input",
}


def _button(ident: str) -> str:
    match = re.search(rf'<button[^>]*id="{ident}"[^>]*>.*?</button>', HTML, re.S)
    assert match, f"{ident} is missing from index.html"
    return match.group(0)


def test_every_box_has_a_quiet_labelled_icon_button_that_starts_hidden() -> None:
    for ident in BUTTONS:
        tag = _button(ident)
        #: INBOX 1567: Capture's button is Clear all now; the title and the note have their own x.
        name = "Clear all" if ident == "capture-clear" else "Clear"
        assert f'aria-label="{name}"' in tag and f'title="{name}"' in tag
        classes = re.search(r'class="([^"]*)"', tag).group(1).split()
        assert {"ghost", "icon-only", "small", "field-clear", "hidden"} <= set(classes), ident
        assert "ph-eraser" in tag


def test_the_table_names_each_button_and_its_box() -> None:
    for ident, box in BUTTONS.items():
        assert f'button: "{ident}"' in JS
        assert f'"{box}"' in JS


def test_capture_clears_the_title_the_tags_and_the_staged_files_and_undo_returns_them() -> None:
    assert '["entry-content", "entry-title", "entry-tags"]' in JS
    assert "captureStagedFiles = []" in JS and "captureStagedFiles = [...files, ...captureStagedFiles]" in JS


def test_undo_is_the_toast_recipe_or_the_status_line_under_a_dialog() -> None:
    assert 'toastAction(spec.said || "Cleared.", "Undo", () => { settleUndoFromToast(step); undo(); })' in JS
    # A modal dialog and the agent's overlay are drawn above the toasts.
    assert 'status: "quick-note-status"' in JS and 'status: "command-palette-status"' in JS


def test_undo_never_writes_over_what_was_typed_since() -> None:
    assert '"\\n\\n"' in JS and "Typed since" in JS


def test_escape_is_not_touched_and_the_piece_is_lazy() -> None:
    assert "Escape" not in JS.replace("Escape is not touched", "")
    assert re.search(r'fieldClear:\s*\["/js/field-clear\.js"\]', lazy_modules_source())
    assert '<script src="/js/field-clear.js' not in HTML, "it loads after boot, not as a boot script"


def test_the_capture_button_sits_in_the_boxs_own_foot() -> None:
    foot = re.search(r'<div class="note-composer-foot">(.*?)\n            </div>', HTML, re.S).group(1)
    assert 'id="capture-clear"' in foot and 'id="entry-count"' in foot


def test_no_poll_a_value_written_by_code_still_shows_the_button() -> None:
    """Audit 2026-10-05, FE-18: a one-second interval re-synced every button
    for the whole session. Each box's `value` setter is wrapped instead, and
    the staged-files list syncs when it redraws."""
    code = "\n".join(line for line in JS.split("\n") if not line.lstrip().startswith("//"))
    assert "setInterval" not in code
    assert "fieldClearWatchValue(box, spec)" in code
    wiring = (ROOT / "frontend" / "js" / "settings-wiring.js").read_text(encoding="utf-8")
    start = wiring.index("function renderCaptureFiles(")
    assert "fieldClearSyncAll()" in wiring[start : wiring.index("\n}\n", start)]


def _surface_of(ident: str) -> str | None:
    """The lazily built surface whose markup holds the id, or None for boot markup.

    The suite reads each surface as a `<template data-surface>` (tests/conftest.py); the page ships a script. A help
    card inside one is a `<template>` of its own, so the tags are counted rather than the first close taken.
    """
    open_surfaces: list[str | None] = []
    for tag in re.finditer(r'<template\b([^>]*)>|</template>|\bid="([^"]+)"', HTML):
        if tag[0] == "</template>":
            open_surfaces.pop()
        elif tag[2] is None:
            named = re.search(r'data-surface="([^"]+)"', tag[1])
            open_surfaces.append(named[1] if named else None)
        elif tag[2] == ident:
            return next((name for name in open_surfaces if name), None)
    return None


def test_a_box_in_a_lazy_surface_is_wired_when_that_surface_is_built() -> None:
    #: Owner regression 2026-11-12: Capture's three buttons never showed. The Notes and Chat
    #: surfaces are built on first open, after this file loads, so a spec wired at load found no box.
    table = JS[JS.index("const FIELD_CLEARS") : JS.index("function fieldClearBoxes")]
    rows = table.split('button: "')[1:]
    assert len(rows) >= 7
    for row in rows:
        button = row.split('"', 1)[0]
        field = re.search(r'fields: \["([^"]+)"', row).group(1)
        named = re.search(r'surface: "([^"]+)"', row)
        assert (named.group(1) if named else None) == _surface_of(field), button



def _js_function(name: str) -> str:
    start = JS.index(f"function {name}(")
    depth, i = 0, JS.index("{", start)
    for j in range(i, len(JS)):
        depth += {"{": 1, "}": -1}.get(JS[j], 0)
        if depth == 0:
            return JS[start : j + 1]
    raise AssertionError(name)


def test_an_empty_box_turned_right_to_left_by_the_browser_reads_left_to_right_again() -> None:
    # L-ui-modernisation-309: Ctrl+Right Shift in Windows Chromium writes dir="rtl" on the focused
    # field and fires `input`; the empty Ask box then drew its ghost at the right, "?" first, with
    # the caret after it (measured in Chromium with dir="rtl": placeholder x 491 to 680, caret 679,
    # against 8 to 198 and caret 8). An empty box goes back to dir="auto"; typed words keep theirs.
    import json
    import shutil
    import subprocess

    import pytest

    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    assert 'document.addEventListener("input", fieldDirectionReset, true)' in JS
    script = (
        "class HTMLInputElement { constructor(v, d) { this.value = v; this.attrs = d ? { dir: d } : {}; }"
        " getAttribute(n) { return this.attrs[n] ?? null; } setAttribute(n, v) { this.attrs[n] = v; } }"
        "class HTMLTextAreaElement extends HTMLInputElement {}"
        + _js_function("fieldDirectionReset")
        + ";const boxes = [new HTMLInputElement('', 'rtl'), new HTMLTextAreaElement('', 'ltr'),"
        " new HTMLInputElement('typed', 'rtl'), new HTMLInputElement('', null), new HTMLInputElement('', 'auto')];"
        "for (const target of boxes) fieldDirectionReset({ target });"
        "fieldDirectionReset({ target: { value: '', attrs: { dir: 'rtl' } } });"
        "console.log(JSON.stringify(boxes.map((b) => b.getAttribute('dir'))));"
    )
    out = subprocess.run([node, "-e", script], capture_output=True, text=True, check=True, timeout=30).stdout
    assert json.loads(out) == ["auto", "auto", "rtl", None, "auto"]


def test_the_inline_clear_stands_outside_the_line_gutter():
    """The gutter's wrap is a row, so an anchor put in it stood left of the text: "Clear the note" measured x 256
    where the box starts at 291 (1440), whenever the gutter mounted before this lazy file (2026-12-22)."""
    from pathlib import Path

    src = (Path(__file__).resolve().parents[1] / "frontend" / "js" / "field-clear.js").read_text(encoding="utf-8")
    assert '(field.closest(".gutter-wrap") || field).before(anchor);' in src
