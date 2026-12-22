"""Source text: the one capture function is cut out of the shipped JS and run in node with a fake key press."""

import json
import re
import shutil
import subprocess

import pytest

from tests._app_js import app_js_text

needs_node = pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")


def _taken(src: str) -> str:
    return re.search(r"const TAKEN_KEYS = (new Set\([^;]+\));", src)[1]


def _press(row: str | None, combo: str = "Z", key: str = "z") -> dict:
    """A "z" while Search is being rebound, typed with focus in `row`'s key chip, or in no chip."""
    src = app_js_text()
    start = src.index("function captureShortcutKey(")
    body = src[start : src.index("\n}\n", start) + 2]
    chip = "null" if row is None else f"{{closest: () => ({{dataset: {{shortcut: {json.dumps(row)}}}}})}}"
    script = (
        "let capturingShortcut = 'search';"
        "const shortcuts = {search: {keys: '/', label: 'Search'}};"
        f"const comboFromEvent = () => {json.dumps(combo)}, said = [], TAKEN_KEYS = {_taken(src)};"
        "const saveShortcutOverrides = () => {}, setShortcutStatus = (text) => said.push(text), setShortcutStatusError = () => {}, renderShortcutList = () => {};"
        f"{body}\nconst chip = {chip};"
        f"const taken = captureShortcutKey({{key: {json.dumps(key)}, target: {{closest: () => chip}}}});"
        "process.stdout.write(JSON.stringify({taken, keys: shortcuts.search.keys, capturing: capturingShortcut, said: said.at(-1)}));"
    )
    run = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True)
    return json.loads(run.stdout)


@needs_node
def test_a_key_typed_after_leaving_the_row_is_not_swallowed():
    #: Settings closed mid-rebind: the next letter typed in a note became the shortcut.
    assert _press(None) == {"taken": False, "keys": "/", "capturing": None, "said": ""}


@needs_node
def test_a_key_on_the_row_being_changed_is_taken():
    assert _press("search") == {"taken": True, "keys": "Z", "capturing": None, "said": "Set to Z."}


@needs_node
def test_delete_leaves_the_action_without_a_key():
    #: L-general-3386: a shortcut can be cleared, not only changed.
    assert _press("search", "Delete", "Delete") == {"taken": True, "keys": "", "capturing": None, "said": "No key for: Search."}


@needs_node
def test_a_key_the_browser_or_windows_keeps_is_refused():
    for combo in ("Ctrl+W", "Alt+F4", "Ctrl+Shift+T"):
        got = _press("search", combo, combo[-1])
        assert (got["taken"], got["keys"], got["capturing"]) == (True, "/", "search"), combo
        assert "browser or Windows" in got["said"]


def test_a_cleared_key_stays_cleared():
    src = app_js_text()
    assert "saved[id] ?? def.keys" in src, "an empty string is a choice, not a missing one"
