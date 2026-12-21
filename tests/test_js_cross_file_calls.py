"""Source text: scans scripts for calls no scope resolves, which pytest cannot run. No script calls a function it cannot see (L-documents-2120).

All of `frontend/js` is classic scripts in one global scope, and a file wrapped
in an IIFE shares only what it puts on `window`. A call to a wrapped file's
unexported function is a ReferenceError at run time, and three such calls threw
in 2026-12 before anything noticed. `scripts/js_undef_calls.js` parses every
script with the acorn bundled in node (`--expose-internals`, so no npm
dependency), resolves each call's callee through its scopes, and reports the
calls whose name is a function declared in some file, but is not in scope there
and is not a top-level name or `window` export of any file. Skips without node.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "frontend" / "js"


def _scan(files: list[Path]) -> dict:
    out = subprocess.run(
        ["node", "--expose-internals", str(ROOT / "scripts" / "js_undef_calls.js")],
        input=json.dumps({"files": [str(f) for f in files]}),
        capture_output=True,
        text=True,
        timeout=100,
        check=True,
    ).stdout
    return json.loads(out or "{}")


def _app_files() -> list[Path]:
    # Workers run in their own realm (`self.postMessage`, importScripts).
    return [
        p
        for p in sorted(JS.glob("*.js"))
        if "worker" not in p.name and "self.postMessage" not in p.read_text(encoding="utf-8")
    ]


@pytest.mark.skipif(shutil.which("node") is None, reason="node missing")
def test_no_call_to_a_function_the_caller_cannot_see():
    hits = _scan(_app_files())
    assert not hits, "calls to a name defined in another file but not visible here: " + json.dumps(hits)


@pytest.mark.skipif(shutil.which("node") is None, reason="node missing")
def test_scanner_finds_a_call_across_a_wrapper(tmp_path):
    a = tmp_path / "a.js"
    a.write_text("(() => {\n  function hidden() {}\n  function shown() {}\n  Object.assign(window, { shown });\n})();\n")
    b = tmp_path / "b.js"
    b.write_text("function ok() { shown(); }\nfunction bad() { hidden(); }\nfunction local(hidden) { hidden(); }\n")
    assert _scan([a, b]) == {str(b): [[2, "hidden"]]}


def test_entry_edit_selection_reads_the_note_slice():
    src = (JS / "editor-selection-bar.js").read_text(encoding="utf-8")
    assert "editingId" not in src.replace("`editingId` global", "")
    assert 'appState.get("note")' in src
