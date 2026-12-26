"""The owner's lag log, 2026-12-22: a list opened by key took 536 ms and the frame after it 448 ms.

Any key outside a field woke the resting companion, which played about a hundred loops for two seconds: 900 ms of main
thread at 4x CPU after one arrow, 10 with no companion. A far press already passed it by (`rest.far`). Run in node.
"""

from __future__ import annotations

import json
import shutil
import subprocess

import pytest

from tests._app_js import frontend_text

LIFE = frontend_text("atlas-life.js")


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
def test_only_its_own_keys_and_a_fields_enter_wake_it() -> None:
    start = LIFE.index("atlasTailCalm.rest.mine = (")
    code = (
        "const atlasTailCalm = { rest: {} };\n"
        + LIFE[start : LIFE.index(";\n", start) + 2]
        + """
const at = (...in_) => ({ closest: (q) => (in_.some((s) => q.split(", ").includes(s)) ? {} : null) });
const key = (k, target) => atlasTailCalm.rest.mine({ key: k, target });
console.log(JSON.stringify({
  arrow: key("ArrowDown", at()), escape: key("Escape", at()), enterOnAButton: key("Enter", at()), typing: key("a", at("textarea")),
  send: key("Enter", at("textarea")), onIt: key(" ", at("#nm-buddy")), noTarget: key("ArrowDown", {}),
}));"""
    )
    run = subprocess.run(["node", "-e", code], capture_output=True, text=True, timeout=30)
    assert run.returncode == 0, run.stderr[-1500:]
    got = json.loads(run.stdout)
    assert [name for name, wakes in got.items() if wakes] == ["send", "onIt"]
