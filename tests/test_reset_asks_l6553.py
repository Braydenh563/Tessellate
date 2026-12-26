"""Source text: that each bulk reset asks is read from its function, as most are wired to a live page; what the callers
do with the answer is run in node with the answer stubbed.

L-ui-modernisation-6553: every reset that puts back more than one thing lists what it would change and lets any of it
be kept (the owner, 2026-12-23 to 26). One dialog, `askReset` (reset-ask.js)."""

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

JS = Path(__file__).resolve().parents[1] / "frontend" / "js"

#: Each bulk reset and the function that runs it. A new one is added here with its `askReset`.
ASKING = [
    ("settings-appearance.js", "resetAppearance"),
    ("settings-appearance.js", "resetBackground"),
    ("settings-rows.js", "resetSettingSection"),
    ("settings-controls-appearance.js", "clearManualOverrides"),
]


def _function(file: str, name: str) -> str:
    src = (JS / file).read_text(encoding="utf-8")
    found = re.search(rf"^( *)(async )?function {re.escape(name)}\(", src, re.M)
    assert found, f"{file}: no function {name}"
    end = re.compile(rf"^{found[1]}}}\n", re.M).search(src, found.start())
    return src[found.start() : end.end()]


def _node(script: str):
    node = shutil.which("node")
    if node is None:
        pytest.skip("node is not installed")
    done = subprocess.run([node, "-e", script], capture_output=True, text=True, timeout=60, check=True)
    return json.loads(done.stdout)


@pytest.mark.parametrize(("file", "name"), ASKING, ids=[name for _, name in ASKING])
def test_source_text_every_bulk_reset_asks(file, name):
    """Source text: the list of resets is the point, and most of them are wired to a live page."""
    assert "askReset(" in _function(file, name)


def test_with_nothing_to_change_there_is_no_dialog():
    script = (
        "const said = []; const toast = (words) => said.push(words);\n"
        "const document = { createElement() { throw new Error('a dialog was built'); } };\n"
        + _function("reset-ask.js", "askReset")
        + "(async () => console.log(JSON.stringify([await askReset('T', [], { same: 'Already there.' }),"
        " await askReset('T', [], { allowNone: true }), said])))();"
    )
    assert _node(script) == [None, [], ["Already there."]]


def test_the_settings_header_reset_leaves_an_unticked_setting_alone():
    script = (
        "const rows = [{ id: 'a' }, { id: 'b' }, { id: 'c' }]; const reset = []; let asked;\n"
        "const settingRowsIn = () => rows; const settingRowName = (row) => 'Name ' + row.id;\n"
        "const settingRowEl = (row) => ({ classList: { contains: () => row.id !== 'c' } });\n"
        "const settingDefaultWords = () => 'off';\n"
        "const askReset = async (title, items) => { asked = items; return ['b']; };\n"
        "const resetSettingRow = (row) => reset.push(row.id);\n"
        "const resetSettingRows = (many) => reset.push(...many.map((row) => row.id));\n"
        + _function("settings-rows.js", "resetSettingSection")
        + "resetSettingSection({}).then(() => console.log(JSON.stringify([asked.map((item) => item.label), reset])));"
    )
    assert _node(script) == [["Name a", "Name b"], ["b"]]


def test_the_background_reset_leaves_an_unticked_choice_alone():
    src = (JS / "settings-appearance.js").read_text(encoding="utf-8")
    rows = src[src.index("  const BG_ROWS = [") : src.index("\n  ];\n", src.index("  const BG_ROWS = [")) + 6]
    script = (
        "const stored = new Map([['bg-style', 'moon'], ['bg-intensity', '80'], ['bg-mix', 'a,b']]);\n"
        "const prefs = { has: (k) => stored.has(k), get: (k) => stored.get(k), remove: (k) => stored.delete(k), set: (k, v) => stored.set(k, v) };\n"
        "const settingsLook = {}; const restartBackground = () => {}; const toast = () => {};\n"
        "const askReset = async (title, items) => items.map((item) => item.key).filter((key) => key !== 'Intensity');\n"
        + rows
        + _function("settings-appearance.js", "resetBackground")
        + "resetBackground().then(() => console.log(JSON.stringify([...stored.keys()])));"
    )
    assert _node(script) == ["bg-intensity"]
