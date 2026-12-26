"""Source text: these are menu and shortcut-sheet rows built in browser JavaScript; each was also driven in Chromium.

L-documents-216 (keys sheet), 222 (Debug and Tests rows on every screen), 211 (prose rows hidden in a code file).
"""

from __future__ import annotations

import re
from pathlib import Path

JS = Path(__file__).resolve().parent.parent / "frontend" / "js"


def _read(name: str) -> str:
    return (JS / name).read_text(encoding="utf-8")


def _row(source: str, row_id: str) -> str:
    start = source.index(f'{{ id: "{row_id}",')
    return source[start : source.index("\n", start)]


def test_prose_rows_stay_out_of_a_code_files_key_sheet():
    commands = _read("documents-commands.js")
    for row_id in ("comment", "move-block-up", "move-block-down", "typewriter", "goal", "extract", "map-headings", "case-title"):
        start = commands.index(f'{{ id: "{row_id}",')
        head = commands[start : commands.index("run:", start)]
        assert "prose: true" in head, row_id


def test_the_keys_a_code_file_really_has_are_listed():
    commands = _read("documents-commands.js")
    for keys in ("Ctrl+/", "Alt+↑ / Alt+↓", "Ctrl+Shift+K", "Ctrl+D", "Alt+click", "Ctrl+Space"):
        assert re.search(rf'keys: "{re.escape(keys)}", code: true', commands), keys


def test_debug_and_tests_are_reached_at_every_width():
    """They were rows of the More menu; they are rows of Run's own menu now, which a phone has too."""
    kind = _read("documents-file-kind.js")
    rows = kind[kind.index("function docRunMenuRows") : kind.index("function docRunMenuMount")]
    #: Moved with core/runtable.py (L-general-4516): both go through `offered`, always listed, muted with the reason where a type has none.
    assert 'offered("debug", "Debug", way.no_debug)' in rows and 'offered("run-tests", "Run tests", way.no_tests)' in rows
    assert 'return { ...docRunMenuRow(id, label, "run"), ...muted };' in rows


def test_a_code_file_hides_the_prose_menu_rows():
    kind = _read("documents-file-kind.js")
    assert '"doc-dim-others", "doc-serif", "doc-margin-reader", "doc-autocorrect-row", "doc-autocorrect-here-row", "doc-goal-row"]' in kind
    assert 'toggle("hidden", code || type.ext === "mmd")' in kind


def test_a_documents_run_output_is_kept_and_its_panel_returns():
    """L-documents-224: Chromium: run A, open B, return to A: the panel is back with its rows and says "Stopped when you left."."""
    debug = _read("documents-code-debug.js")
    assert "DOC_PANEL.stash(docRun)" in debug and "DOC_PANEL.adopt(docRun)" in debug
    assert "Stopped when you left." in debug
    assert "DOC_PANEL.reopen()" in _read("documents-surface.js")
    assert "DOC_PANEL.kept.delete(" in _read("documents-code-run.js")


def test_the_dock_title_keeps_a_readable_floor():
    """L-documents-210: Chromium at 390 wide measured the title 99px; the rule that keeps it from being crushed must stay at 80px or more."""
    css = (JS.parent / "css" / "library-lazy.css").read_text(encoding="utf-8")
    block = css[css.index(".doc-title-input {") :]
    block = block[: block.index("}")]
    floor = re.search(r"min-width:\s*([\d.]+)rem", block)
    assert floor and float(floor.group(1)) * 16 >= 80
