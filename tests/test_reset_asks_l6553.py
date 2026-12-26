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
    ("settings-controls-appearance.js", "resetSampling"),
    ("settings-controls.js", "resetSearchRelevance"),
    ("settings-controls.js", "resetAllFeatureModels"),
    ("settings-controls-lan.js", "resetAddressNames"),
    ("settings-controls-learned.js", "learnedBulk"),
    ("settings-sections.js", "resetCurrencyRates"),
    ("settings-models.js", "resetModelHardware"),
    ("companion-settings.js", "resetProfileLook"),
    ("graph.js", "graphResetToDefaults"),
    ("dash-hero.js", "buildLook"),
    ("print-dialog.js", "resetChoices"),
    ("shortcut-run.js", "resetShortcuts"),
]

#: Named functions that hold a reset as an inline one (a menu entry's `run`, a property).
ASKING_AT = [
    ("dashboard-focus.js", 'label: "ph:arrow-counter-clockwise Reset quick access"'),
    ("dashboard-widgets.js", "dashWidgetsReset.ask = async () => {"),
]


@pytest.mark.parametrize(("file", "anchor"), ASKING_AT, ids=[file for file, _ in ASKING_AT])
def test_source_text_the_menu_and_dashboard_resets_ask(file, anchor):
    """Source text: a menu entry and a property, both wired to a live page."""
    src = (JS / file).read_text(encoding="utf-8")
    assert "askReset(" in src[src.index(anchor) :][:1400]


def test_every_graph_default_is_in_one_section_of_the_question():
    """Source text: a key left out would be reset by nothing, and the map would still say it is on its defaults."""
    src = (JS / "graph.js").read_text(encoding="utf-8")
    defaults = src[src.index("const GRAPH_DEFAULTS = {") : src.index("\n};\n", src.index("const GRAPH_DEFAULTS = {"))]
    keys = re.findall(r'^  "?([A-Za-z][\w-]*)"?:', defaults, re.M)
    table = src[src.index("const GRAPH_RESET_SECTIONS = [") : src.index("\n];\n", src.index("const GRAPH_RESET_SECTIONS = ["))]
    asked = [key for row in re.findall(r'\["[^"]+", \[(.*?)\]\]', table, re.S) for key in re.findall(r'"([A-Za-z][\w-]*)"', row)]
    assert len(keys) > 40
    assert sorted(asked) == sorted(keys)


def _resets(file: str, name: str, setup: str, keep: str, result: str):
    """Run one reset with everything ticked but `keep`."""
    script = (
        setup
        + f"const askReset = async (title, items) => items.map((item) => item.key).filter((key) => key !== {keep!r});\n"
        + _function(file, name)
        + f"{name}().then(() => console.log(JSON.stringify({result})));"
    )
    return _node(script)


def test_the_shortcut_reset_keeps_an_unticked_change():
    setup = (
        "const DEFAULT_SHORTCUTS = { a: { keys: 'Ctrl+A', label: 'A' }, b: { keys: 'Ctrl+B', label: 'B' } };\n"
        "const SHORTCUT_STORE = 's'; let stored = { a: 'Alt+1', b: 'Alt+2' };\n"
        "const prefs = { json: () => stored, setJSON: (k, v) => { stored = v; }, remove: () => { stored = {}; } };\n"
        "const load = () => Object.fromEntries(Object.entries(DEFAULT_SHORTCUTS).map(([id, d]) => [id, { ...d, keys: stored[id] ?? d.keys }]));\n"
        "const loadShortcuts = load; let shortcuts = load(); const chordLabel = (k) => k; const toast = () => {};\n"
        "const restampShortcutHints = () => {}; const renderShortcutList = () => {};\n"
    )
    assert _resets("shortcut-run.js", "resetShortcuts", setup, "b", "stored") == {"b": "Alt+2"}


def test_the_sampling_reset_keeps_an_unticked_setting():
    setup = (
        "const samplingState = { overrides: { top_k: 9, top_p: 0.5 }, knobs: [{ name: 'top_k', label: 'K' }, { name: 'top_p', label: 'P' }] };\n"
        "let sent; const apiJson = async (path, opts) => { sent = JSON.parse(opts.body); };\n"
        "const offerUndo = () => {}; const loadSamplingSettings = async () => {}; const toast = () => {};\n"
    )
    assert _resets("settings-controls-appearance.js", "resetSampling", setup, "top_p", "sent") == {"overrides": {"top_p": 0.5}}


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
