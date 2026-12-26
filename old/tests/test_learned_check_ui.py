"""Decision 68's panel half: the bar's button, the box, the undo and the flag marks.

Source-level, like the other Settings panel tests: the behaviour itself was
driven in the app (CHANGELOG, audit68-1101)."""

from __future__ import annotations

import re
from pathlib import Path
from tests._app_js import index_html_text, with_pieces

ROOT = Path(__file__).resolve().parents[1]
HTML = index_html_text()
CONTROLS = with_pieces("settings-controls.js")
BOOT = (ROOT / "frontend" / "js" / "settings.js").read_text(encoding="utf-8")


def _section(html: str, ident: str) -> str:
    start = html.index(f'id="{ident}"')
    return html[start : start + 1500]


def test_the_button_is_in_the_learned_group_and_the_box_has_its_undo():
    # Intent moved (L-ui-modernisation-2868): the pane is a group of What it knows about you, so the
    # button left the pane's bar for a row under the list it checks.
    group = HTML[HTML.index('id="settings-learned"') :].split("</details>", 1)[0]
    assert 'id="learned-check"' in group and "Check what it learned" in group
    assert 'id="learned-check-undo"' in _section(HTML, "learned-check-result")
    assert 'data-job-line="learned-audit"' in HTML  # the run's lines, INBOX 805's ledger


def test_all_of_it_is_in_the_lazy_settings_file_not_the_boot_files():
    for name in ("learnedCheckRun", "learnedCheckPutBack", "learnedCheckMark", "learnedCheckShow"):
        assert f"function {name}(" in CONTROLS or f"async function {name}(" in CONTROLS
        assert name not in BOOT
    assert "/learned/audit/run" not in BOOT


def test_a_check_leaves_an_undo_step_with_a_redo_and_the_boxs_undo_leaves_one_too():
    run = CONTROLS[CONTROLS.index("async function learnedCheckRun()") : CONTROLS.index("async function learnedCheckPutBack()")]
    assert "pushRoutePairUndo(" in run and '"/learned/audit/undo"' in run and '"/learned/audit/redo"' in run
    back = CONTROLS[CONTROLS.index("async function learnedCheckPutBack()") :]
    assert back.index("/learned/audit/undo") < back.index("pushUndo(") < back.index("/learned/audit/redo")


def test_the_flag_mark_is_added_once_per_row_and_follows_every_redraw():
    mark = CONTROLS[CONTROLS.index("function learnedCheckMark()") : CONTROLS.index("async function learnedCheckRefresh(")]
    assert 'querySelector(".learned-flag")' in mark and "factId" in mark
    # The check moved beside the rest of the page's learning (settings-controls-adapt.js, the size cap): every draw calls it.
    js = ROOT / "frontend" / "js"
    draws = (js / "settings-controls-learned.js").read_text(encoding="utf-8").split("async function renderLearnedList()", 1)[1].split("\n  }\n", 1)[0]
    assert draws.rstrip().endswith("await SC.learnedCheckDrawn?.();")
    assert "SC.learnedCheckDrawn = async () => {" in (js / "settings-controls-adapt.js").read_text(encoding="utf-8")
    assert "MutationObserver" not in CONTROLS[CONTROLS.index("// ---- Check what it learned") :].replace("A call and not a MutationObserver", "")


def test_the_copy_is_house_style():
    """Reads the section's script because copy lives in string literals (no em-dashes, no exclamation marks), which only the source shows."""
    # The section's own file: the joined pieces carry the next file (About's facts) after it.
    learned = (ROOT / "frontend" / "js" / "settings-controls-adapt.js").read_text(encoding="utf-8")
    block = learned[learned.index("// ---- Check what it learned") :]
    strings = re.findall(r'`([^`]*)`|"([^"\n]{12,})"', block)
    for first, second in strings:
        text = first or second
        assert chr(0x2014) not in text and "!" not in text and "Oops" not in text, text


def test_every_row_selection_tick_is_on_the_select_check_recipe():
    """A row's selection tick picks it for the bar's actions; it is not a setting and is
    not kept. `select-check` says so to the app's styles and to the Settings sweep, which
    presses every other box and reads it back after a reload: the Learned list's tick was
    off the recipe, so a notebook holding four facts failed deepflows settings @390 dark
    with "4 did not persist" (tension, answered, Claim, Open question), measured
    2026-11-29 on a fresh data dir, 0 facts pass and 4 seeded facts fail."""
    js_dir = ROOT / "frontend" / "js"
    for path in sorted(js_dir.glob("*.js")):
        text = path.read_text(encoding="utf-8")
        for match in re.finditer(r'setAttribute\("aria-label", "Select this', text):
            before = text[max(0, match.start() - 300) : match.start()]
            assert "select-check" in before, f"{path.name}: a 'Select this' tick without select-check"
