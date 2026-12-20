"""Source text: the helper is a slice of a classic script with no export, so node runs that slice (L-documents-295: `arr.` offers array members, not catch and finally)."""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = (ROOT / "frontend" / "js" / "documents-code-check.js").read_text(encoding="utf-8")


def _infer(code: str, name: str) -> str:
    block = SRC.split("const DOC_JS_TYPE_MEMBERS", 1)[1].split("//: The keys of", 1)[0]
    script = "const DOC_JS_TYPE_MEMBERS" + block + "\nconsole.log(JSON.stringify([docJsInferType(%s, %s), DOC_JS_TYPE_MEMBERS]));" % (json.dumps(code), json.dumps(name))
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout
    return json.loads(out)


def test_array_string_and_promise_are_told_apart():
    cases = {
        "const arr=[1]": "array",
        "let s = 'a'": "string",
        "const p = fetch(u)": "promise",
        "const p = new Promise(r => r())": "promise",
        "const x = foo()": "",
    }
    for code, want in cases.items():
        assert _infer(code, code.split()[1].split("=")[0])[0] == want, code


def test_array_members_drop_promise_only_ones():
    members = _infer("const arr=[1]", "arr")[1]
    assert "map" in members["array"].split() and "catch" not in members["array"].split()
    assert "endsWith" not in members["array"].split() and "finally" not in members["array"].split()


def test_source_uses_the_inferred_kind_only_for_an_unlisted_name():
    assert re.search(r"kind \? rows\(DOC_JS_TYPE_MEMBERS\[kind\]", SRC)
