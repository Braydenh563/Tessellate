"""Source text run in node: what the phone's Settings jump list says once a pane's group is picked from it
(settings-find.js `settingsIndexJump`). Review of 2026-12-22: on Adapt to me at 390 it read "What it learned ..."
(the pane's first group, cut off), which is the name of another pane. It names the pane; its group rows only jump.
`settingsIndexMark` no longer writes to it at all (test_scroll_listener_cost.py)."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

JS = Path(__file__).resolve().parents[1] / "frontend" / "js" / "settings-find.js"
NODE = shutil.which("node")

PROBE = r"""
const src = require("fs").readFileSync(process.argv[1], "utf8");
const start = src.indexOf("function settingsIndexJump(name, heads) {");
const fill = src.slice(start, src.indexOf("\n  }\n", start) + 4);
const log = [];
let change;
const option = { after() {} };
const jump = { value: "adapt", querySelector: () => option, addEventListener: (_type, fn) => (change = fn) };
const run = require("vm").runInNewContext(`(${fill})`, {
  CSS: { escape: (s) => s }, window: { echoSettingsPaneTitle: (s) => log.push(`echo ${s.value}`) },
  document: { querySelector: () => jump, createElement: () => ({ dataset: {}, after() {} }) },
  settingsIndexList: (pane) => ({ querySelectorAll: () => [{ _head: "first" }, { _head: "second" }] }),
  settingsIndexGo: (pane, head) => log.push(`go ${pane} ${head} showing ${jump.value}`),
});
run("adapt", [{ label: "one" }, { label: "two" }]);
jump.value = "adapt#1";  // a group row picked from the list
change();
console.log(JSON.stringify({ value: jump.value, log }));
"""


@pytest.fixture(scope="module")
def run():
    if not NODE:
        pytest.skip("node is not installed")
    out = subprocess.run([NODE, "-e", PROBE, str(JS)], capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


def test_a_picked_group_jumps_there_and_the_list_names_the_pane_again(run):
    assert run["value"] == "adapt"
    #: The pane's name is back before the head is measured: the title it hides would move the head.
    assert run["log"] == ["echo adapt", "go adapt second showing adapt"]
