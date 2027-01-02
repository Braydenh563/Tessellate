"""The documents editor's command table (DOCUMENTS_PLAN Phase 4 item 4).

One table feeds two surfaces: the command palette's "This document" group and
the `?` sheet's editor section. The suite cannot see the DOM, so what it can
check is the thing that actually breaks: a row pointing at a control that is
not in `index.html` any more looks perfectly correct in the table and does
nothing at all when pressed, which is the "a feature that never ran once"
shape CLAUDE.md's review list puts second.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from tests._app_js import documents_text

ROOT = Path(__file__).resolve().parents[1]
DOCUMENTS_VIEW_JS = ROOT / "frontend" / "js" / "documents-view.js"
INDEX_HTML = ROOT / "frontend" / "index.html"


@pytest.fixture(scope="module")
def table() -> str:
    source = documents_text()
    start = source.index("// DOC-COMMANDS-BEGIN")
    end = source.index("// DOC-COMMANDS-END")
    return source[start:end]


def test_the_table_exists_and_is_bracketed(table):
    assert re.search(r"const DOC_COMMANDS = (appName\.live\()?\[", table)


def test_every_control_a_command_presses_is_in_the_markup(table):
    """`docRunControl` clicks a control by id rather than copying its handler,
    which is the only way the palette and the dock cannot drift apart. The
    price is that a removed or renamed id is a dead command, so it is checked
    here. A row the dock's own script makes (the boot document's element cap)
    is a control too: its id is read where it is made."""
    markup = INDEX_HTML.read_text(encoding="utf-8")
    made = (INDEX_HTML.parent / "js" / "documents-file-kind.js").read_text(encoding="utf-8")
    ids = set(re.findall(r'id="([^"]+)"', markup)) | set(re.findall(r'(?:\bid: |row\.id = )"(doc-[^"]+)"', made))
    pressed = set(re.findall(r'docRunControl\("([^"]+)"', table))
    assert pressed, "no command reaches a control: the table has changed shape"
    missing = sorted(pressed - ids)
    assert not missing, f"commands press controls that do not exist: {missing}"


def test_no_two_commands_claim_the_same_chord(table):
    """Two actions on one key means one of them quietly stops working, which
    is the same rule the app's rebinding dialog enforces for its own list."""
    #: L-documents-216 added `code: true` rows (what CodeMirror's keymaps do in a code file). A code
    #: file and a prose document are never open together, so the same chord may be claimed once in
    #: each; the rule is checked inside each kind.
    for kind in (True, False):
        rows = [
            m
            for line in table.splitlines()
            if (m := re.search(r'keys: "([^"]*)"', line)) and ("code: true" in line) is kind
        ]
        keys = [m.group(1) for m in rows if m.group(1) and m.group(1) != "none"]
        assert keys, "no command carries a chord"
        duplicates = sorted({k for k in keys if keys.count(k) > 1})
        assert not duplicates, f"two commands claim the same chord: {duplicates}"
