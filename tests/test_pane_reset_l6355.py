"""Source text: the dialog needs a browser; the pane's reset logic itself runs in node.

L-general-6355: a pane's "Reset N changes" asks which, and only the ticked rows go back.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

SOURCE = (Path(__file__).resolve().parents[1] / "frontend" / "js" / "settings-rows.js").read_text(encoding="utf-8")
NODE = shutil.which("node")


def _run(changed: int, picked: str):
    fn = re.search(r"^  async function resetSettingSection\(pane\) \{.*?^  \}", SOURCE, re.S | re.M)
    assert fn, "the pane's reset is gone"
    script = f"""
const asked = [], reset = [];
const settingRowsIn = () => {json.dumps([f"r{i}" for i in range(changed)])}.map((id) => ({{ id }}));
const settingRowEl = () => ({{ classList: {{ contains: () => true }} }});
const settingDefaultWords = () => "", settingRowName = (row) => row.id;
const askReset = async (title, items) => (asked.push(items), ((rows) => {picked})(items.map((item) => item.key)));
const resetSettingRow = (row) => reset.push([row.id]);
const resetSettingRows = (rows) => reset.push(rows.map((row) => row.id));
{fn.group(0)}
resetSettingSection({{}}).then(() => console.log(JSON.stringify([asked.length, reset])));
"""
    return json.loads(subprocess.run([NODE, "-e", script], capture_output=True, text=True, check=True).stdout)


pytestmark = pytest.mark.skipif(not NODE, reason="node is not installed")


def test_only_the_ticked_rows_go_back():
    assert _run(3, "[rows[0], rows[2]]") == [1, [["r0", "r2"]]]


def test_cancel_changes_nothing():
    assert _run(3, "null") == [1, []]


def test_one_change_needs_no_dialog():
    assert _run(1, "null") == [0, [["r0"]]]


def test_the_controls_own_saves_do_not_take_over_the_undo():
    """Each save's notice replaced the reset's toast, so Undo put back one row of three."""
    data = (Path(__file__).resolve().parents[1] / "frontend" / "js" / "settings-data.js").read_text(encoding="utf-8")
    rows = re.search(r"^  function resetSettingRows\(.*?^  \}", SOURCE, re.S | re.M).group(0)
    assert "settingsLook.hush = Date.now()" in rows.split("for (const")[0]
    note = re.search(r"^  function noteSettingChange\(.*?sig", data, re.S | re.M).group(0)
    assert "if (settingsLook.hush > change.at) quiet = true;" in note
