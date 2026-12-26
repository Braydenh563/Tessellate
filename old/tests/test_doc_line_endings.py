"""L-documents-2125: a CRLF or CR file keeps its line ending through an edit and a save, and the status bar names it.

Node-driven with the real helpers lifted from `documents-cm-load.js`.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess

import pytest

from tests._app_js import JS_DIR


def _fn(text: str, name: str) -> str:
    match = re.search(rf"^ *function\s+{name}\s*\(", text, re.M)
    assert match, f"{name} is missing"
    depth, i = 0, text.index(") {", match.end()) + 2
    for j in range(i, len(text)):
        depth += {"{": 1, "}": -1}.get(text[j], 0)
        if depth == 0:
            return text[match.start(): j + 1]
    raise AssertionError(name)


def _run(driver: str) -> dict:
    node = shutil.which("node")
    if not node:  # pragma: no cover
        pytest.skip("node is not available")
    load = (JS_DIR / "documents-cm-load.js").read_text(encoding="utf-8")
    src = 'let docEol = "\\n";\n' + "\n".join(_fn(load, n) for n in ("docEolOf", "docEolApply", "docEolName"))
    proc = subprocess.run([node, "-e", src + driver], capture_output=True, text=True, timeout=30, check=False)
    assert proc.returncode == 0, proc.stderr
    return json.loads(proc.stdout.strip().splitlines()[-1])


def test_detects_the_commoner_ending_and_writes_it_back() -> None:
    out = _run(r"""
const r = {};
for (const [k, s] of Object.entries({ crlf: "a\r\nb\r\nc", lf: "a\nb\nc", cr: "a\rb\rc", mixed: "a\r\nb\nc\nd", none: "abc", tie: "a\r\nb\nc" })) {
  docEol = docEolOf(s); r[k] = [JSON.stringify(docEol), docEolApply("x\ny"), docEolName()];
}
console.log(JSON.stringify(r));
""")
    assert out["crlf"] == ['"\\r\\n"', "x\r\ny", "CRLF"]
    assert out["cr"] == ['"\\r"', "x\ry", "CR"]
    assert out["lf"] == ['"\\n"', "x\ny", ""]
    assert out["mixed"][0] == '"\\n"' and out["none"][0] == '"\\n"' and out["tie"][0] == '"\\n"'


def test_save_and_status_use_it() -> None:
    save = (JS_DIR / "documents-save.js").read_text(encoding="utf-8")
    assert "const content = docEolApply(docText());" in save
    status = (JS_DIR / "documents-scroll-status.js").read_text(encoding="utf-8")
    assert "docEolName()" in status
