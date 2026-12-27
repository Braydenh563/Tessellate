"""Source text: the race needs a real browser and a slow file (driven by hand, 0 requests before, 1 after); which buttons it covers is read here.

A button in Settings pressed before its file has arrived is held and pressed again, never lost.

Found on Windows (run 51997984903): Export settings, pressed in the first second of the window, made no request and said
nothing, because settings-rows.js had been asked for and was not in yet.
"""

import json
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "frontend" / "js"
MARKUP = (ROOT / "frontend" / "surfaces" / "settings.html").read_text(encoding="utf-8")


def _late_ids() -> set[str]:
    """Every control whose click is wired by a file that comes after the window: the settingsUi bundle and the rows' file."""
    bundle = re.search(r"settingsUi: \[(.*?)\]", (JS / "lazy-entries.js").read_text(encoding="utf-8"))
    files = [*re.findall(r"/js/([\w-]+\.js)", bundle.group(1)), "settings-rows.js"]
    found = set()
    for name in files:
        for wired in re.findall(r"""SURFACES\.wire\(["`]([^"`]+)["`], "click\"""", (JS / name).read_text(encoding="utf-8")):
            pattern = re.sub(r"\\\$\\\{\w+\\\}", r"[\\w-]+", re.escape(wired))
            found |= set(re.findall(rf'id="({pattern})"', MARKUP)) or {wired}
    return found


def test_every_late_wired_button_is_marked_for_holding():
    late = _late_ids()
    assert {"settings-file-export", "sync-pair", "custom-model-check"} <= late
    unmarked = sorted(i for i in late if f'id="{i}" data-late' not in MARKUP)
    assert not unmarked, f"pressed early these do nothing: add data-late in settings.html: {unmarked}"


def test_the_mark_is_held_by_a_file_that_comes_before_the_window():
    controls = (JS / "settings-controls.js").read_text(encoding="utf-8")
    assert 'addEventListener("click", holdLatePress, true)' in controls and "control.click()" in controls


def test_the_rows_file_wires_as_it_loads():
    rows = (JS / "settings-rows.js").read_text(encoding="utf-8")
    watch = rows[rows.index("function settingRowsWatch") : rows.index("function wireSettingsFile")]
    assert "wireSettingsFile()" not in watch and "SURFACES.wire" not in watch


def test_a_press_before_the_rows_are_in_throws_nothing():
    """CI's companion sweeps on 2026-12-27: "paintSettingRow is not defined" on every press in the window's first second."""
    source = (JS / "settings-controls-appearance.js").read_text(encoding="utf-8")
    body = source[source.index("function noteOwnLooks") : source.index("//: On the page, not on a pane")]
    script = f"""
    const kept = {{ zoom: "1" }}, LOOK_KEYS = [], said = [];
    const prefs = {{ get: (key, other) => kept[key] ?? other }}, ensureModule = async () => true;
    const settingsPrefsSeen = {{ onDevice: (changes) => said.push(...changes) }};
    {body}
    noteOwnLooks({{ target: {{ closest: () => true }} }});
    kept.zoom = "1.1";
    setTimeout(() => console.log(JSON.stringify(said)), 20);
    """
    done = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30)
    assert done.returncode == 0, done.stderr
    assert json.loads(done.stdout) == [{"key": "zoom", "old": "1", "new": "1.1"}]
