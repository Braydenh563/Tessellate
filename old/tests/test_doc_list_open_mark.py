"""Opening a document that is already a row of the sidebar list moves the mark and
does not rebuild the rows (the 2026-12-13 lag log: `Response.json.then` 119 to 127ms
with 46 to 81ms of forced layout). Run in node over `docListMarkOpen`."""

from __future__ import annotations

import json
import shutil
import subprocess

import pytest

from tests._app_js import documents_text

pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="needs node")

SOURCE = documents_text()


def _run(open_id: int, rows: list[int]) -> dict:
    start = SOURCE.index("function docListMarkOpen() {")
    fn = SOURCE[start : SOURCE.index("\n}\n", start) + 3]
    script = (
        "const calls = [];\n"
        f"const rows = {json.dumps(rows)}.map((id) => {{ const on = new Set(); return {{ dataset: {{ obj: 'document:' + id }}, on, classList: {{ toggle: (n, v) => (v ? on.add(n) : on.delete(n)) }} }}; }});\n"
        "const $ = () => ({ children: rows });\n"
        f"let currentDoc = {{ id: {open_id} }};\n"
        "function renderDocList() { calls.push('render'); }\n"
        + fn
        + "\ndocListMarkOpen();\n"
        "console.log(JSON.stringify({ calls, active: rows.filter((r) => r.on.has('active')).map((r) => r.dataset.obj) }));\n"
    )
    result = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30)
    assert result.returncode == 0, result.stderr
    return json.loads(result.stdout.strip().splitlines()[-1])


def test_a_listed_document_only_moves_the_mark():
    out = _run(2, [1, 2, 3])
    assert out == {"calls": [], "active": ["document:2"]}


def test_a_document_not_among_the_rows_draws_the_list():
    assert _run(9, [1, 2, 3])["calls"] == ["render"]
