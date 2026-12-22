"""Source text: the code editor's shell as rearranged on 2026-12-22 (DOCUMENTS_PLAN 21, "The code editor's arrangement").

Layout and presses were measured in Chromium (CHANGELOG has the numbers); these hold the choices a later edit could undo:
one Run with its own menu, a panel head whose actions belong to the tab on show, a problem count with the panel closed,
and rows that carry their tone on an icon.
"""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "frontend" / "js"
CSS = (ROOT / "frontend" / "css" / "library-lazy.css").read_text(encoding="utf-8")


def _js(name: str) -> str:
    return (JS / name).read_text(encoding="utf-8")


def _fn(source: str, name: str) -> str:
    start = source.index(f"function {name}(")
    indent = source[source.rindex("\n", 0, start) + 1 : start].replace("async ", "")
    return source[start : source.index(f"\n{indent}}}\n", start) + len(indent) + 3]


def test_run_has_one_menu_with_every_way_to_run():
    rows = _fn(_js("documents-file-kind.js"), "docRunMenuRows")
    for command in ("run-selection", "run-cell", "run-tests", "debug", "run-timeout", "panel"):
        assert f'"{command}"' in rows, command
    assert "Input lines" in rows


def test_the_menus_shortcuts_are_read_from_the_command_table():
    kind = _js("documents-file-kind.js")
    assert "DOC_COMMANDS.find((" in _fn(kind, "docRunMenuRow")
    assert not re.search(r'keys: "(Shift|Ctrl|F5)', _fn(kind, "docRunMenuRows"))


def test_run_is_a_split_button_whose_caret_names_itself():
    mount = _fn(_js("documents-file-kind.js"), "docRunMenuMount")
    assert '"split-button-caret"' in mount and '"More ways to run"' in mount
    html = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    assert re.search(r'<div class="split-button hidden" id="doc-run-split">\s*<button id="doc-code-run" class="split-button-main small"', html)


def test_debug_and_tests_are_not_also_rows_of_the_more_menu():
    kind = _js("documents-file-kind.js")
    rows = kind[kind.index("const DOC_CODE_PHONE_ROWS") :][:600]
    assert '"Debug"' not in rows and '"Tests"' not in rows


def test_the_panel_head_shows_only_what_its_tab_can_do():
    show = _fn(_js("documents-code-debug.js"), "docRunHeadSync")
    for part in ("testsButton", "live", "queryButton", "clearButton"):
        assert f"docRun.{part}" in show, part
    assert "docRunHeadSync()" in _fn(_js("documents-code-run.js"), "docRunShowTab")


def test_the_panel_has_no_second_run_button():
    assert "Run again" not in _js("documents-code-debug.js")


def test_stop_is_there_only_while_something_runs():
    status = _fn(_js("documents-code-run.js"), "docRunSetStatus")
    assert 'stopButton.classList.toggle("hidden", !running)' in status


def test_the_problem_count_is_kept_with_the_panel_closed():
    run = _js("documents-code-run.js")
    ext = _fn(run, "docRunExtension")
    assert "docRun && update.transactions" not in ext and "docProblemsRender()" in ext
    assert "docProblemsChip(" in _fn(run, "docProblemsRender").split("if (!docRun")[0]


def test_a_row_says_its_tone_on_an_icon_not_a_band():
    theme = _js("documents-cm-theme-rules.js")
    for level in ("error", "warn"):
        rule = re.search(rf'"\.cm-run-row\.is-{level}[^"]*": \{{([^}}]*)\}}', theme)
        assert rule and "backgroundColor" not in rule.group(1), level
    assert "docRunRow.icons" in _fn(_js("documents-code-run.js"), "docRunRow")


def test_debug_says_paused_once_and_starts_in_words():
    render = _fn(_js("documents-code-debug.js"), "docDebugRender")
    assert render.count("Shown while the run is paused.") <= 1
    assert "Start debugging" in render and "setLabel(" in render


def test_the_status_has_a_line_of_its_own_on_a_phone():
    """L-general-3254: at 360 "Stopped by an error." was cut to 73px beside seven icons."""
    phone = CSS[CSS.index("/* The panel on a phone") :][:1600]
    rule = re.search(r"\.cm-run-status:not\(:empty\) \{([^}]*)\}", phone)
    assert rule and "flex: 1 0 100%" in rule.group(1) and "line-clamp" not in rule.group(1)
