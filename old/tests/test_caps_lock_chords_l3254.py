"""L-documents-3254: with Caps Lock on, Ctrl+Shift+A opened the Agent and selected the whole document.

Under Caps Lock the browser names a shifted letter in lower case, and the
editor's keymap then reads Ctrl+Shift+A as Ctrl+A before it looks at Shift
(measured in the app: nine chords did two things or the wrong one, among them
Ctrl+Shift+S, which saved instead of striking through). One listener ahead of
every other gives a chord's letter the case its Shift key says.
"""

from __future__ import annotations

import json
import shutil
import subprocess

import pytest

from tests._app_js import frontend_text

WIRING = frontend_text("settings-wiring.js")


def test_a_chords_letter_has_the_case_its_shift_key_says():
    if shutil.which("node") is None:
        pytest.skip("node is not installed")
    at = WIRING.index("//: **Caps Lock never changes a chord**")
    block = WIRING[at : WIRING.index("}, true);\n", at) + len("}, true);\n")]
    script = (
        """
let hear; const window = { addEventListener: (type, fn, capture) => { if (type === "keydown" && capture) hear = fn; } };
class Key { constructor(key, mods) { this.k = key; Object.assign(this, { ctrlKey: false, metaKey: false, shiftKey: false, altKey: false }, mods); } get key() { return this.k; } }
"""
        + block
        + """
const read = (key, mods) => { const e = new Key(key, mods); hear(e); return e.key; };
console.log(JSON.stringify([
  read("a", { ctrlKey: true, shiftKey: true }), read("s", { metaKey: true, shiftKey: true }), read("B", { ctrlKey: true }),
  read("A", { ctrlKey: true, shiftKey: true }), read("a", {}), read("A", {}), read("a", { ctrlKey: true, altKey: true, shiftKey: true }),
  read("Enter", { ctrlKey: true, shiftKey: true }), read("/", { ctrlKey: true }), read(undefined, { ctrlKey: true }) ?? null,
]));
"""
    )
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    assert json.loads(out.stdout) == ["A", "S", "b", "A", "a", "A", "a", "Enter", "/", None]
