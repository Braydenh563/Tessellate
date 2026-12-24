"""Source text: node-run on the real file, since the companion needs a browser. L-general-876: a poke on the in-app companion says the notebook's next news (with its act),
each press the next one, and a mood line only when nothing is due. Run in node on the real file."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
RUNNER = r"""
const fs = require("fs");
global.window = global;
const spec = JSON.parse(process.argv[2]);
global.prefs = { json: (k, d) => d, setJSON: () => {} };
global.nmb = { keyAt: 0, afterClean: (f) => f() };
global.apiJson = async () => { if (spec.fail) throw new Error("down"); return { remarks: spec.remarks }; };
const said = [];
global.nameMarkSay = (_b, text) => said.push(text);
global.nameMarkLine = () => "MOOD";
global.document = { hidden: false };
const buddy = { isConnected: true, dataset: {}, querySelector: () => null };
new Function(fs.readFileSync(process.argv[1], "utf8")).call(global);
(async () => {
  for (let i = 0; i < spec.pokes; i++) await window.nameMarkBuddyRemark(buddy);
  console.log(JSON.stringify(said));
})();
"""


def _run(remarks, pokes, fail=False):
    out = subprocess.run(
        ["node", "-e", RUNNER, str(ROOT / "frontend/js/companion-remark.js"), json.dumps({"remarks": remarks, "pokes": pokes, "fail": fail})],
        capture_output=True, text=True, check=True, timeout=30,
    )
    return json.loads(out.stdout)


node = pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")


@node
def test_each_poke_says_the_next_thing_due_and_wraps_without_repeating_twice_running():
    remarks = [{"text": "One", "key": "a"}, {"text": "Two", "key": "b"}, {"text": "Three", "key": "c"}]
    said = _run(remarks, 5)
    # L-chat-781 moved the wrap: each remark once, then a mood line, round again, so one fact is never said on every poke.
    assert said == ["One", "Two", "Three", "MOOD", "One"]
    assert all(a != b for a, b in zip(said, said[1:]))


@node
def test_a_poke_with_nothing_due_or_no_answer_says_its_mood_line():
    assert _run([], 2) == ["MOOD", "MOOD"]
    assert _run([{"text": "x", "key": "k"}], 1, fail=True) == ["MOOD"]


def test_the_poke_calls_the_ask_and_the_day_cap_is_only_for_unprompted_remarks():
    build = (ROOT / "frontend/js/avatars-build.js").read_text(encoding="utf-8")
    assert "nameMarkBuddyRemark(buddy);" in build
    lazy = (ROOT / "frontend/js/companion-remark.js").read_text(encoding="utf-8")
    ask = lazy[lazy.index("async function nameMarkRemarkAsk"):]
    assert "nameMarkRemarkMay" not in ask
