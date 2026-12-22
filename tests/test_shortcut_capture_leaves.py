"""Source text: the one capture function is cut out of the shipped JS and run in node with a fake key press."""

import json
import shutil
import subprocess

import pytest

from tests._app_js import app_js_text

needs_node = pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")


def _press(row: str | None) -> dict:
    """A "z" while Search is being rebound, typed with focus in `row`'s key chip, or in no chip."""
    src = app_js_text()
    start = src.index("function captureShortcutKey(")
    body = src[start : src.index("\n}\n", start) + 2]
    chip = "null" if row is None else f"{{closest: () => ({{dataset: {{shortcut: {json.dumps(row)}}}}})}}"
    script = (
        "let capturingShortcut = 'search';"
        "const shortcuts = {search: {keys: '/', label: 'Search'}};"
        "const comboFromEvent = () => 'Z';"
        "const saveShortcutOverrides = () => {}, setShortcutStatus = () => {}, setShortcutStatusError = () => {}, renderShortcutList = () => {};"
        f"{body}\nconst chip = {chip};"
        "const taken = captureShortcutKey({key: 'z', target: {closest: () => chip}});"
        "process.stdout.write(JSON.stringify({taken, keys: shortcuts.search.keys, capturing: capturingShortcut}));"
    )
    run = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True)
    return json.loads(run.stdout)


@needs_node
def test_a_key_typed_after_leaving_the_row_is_not_swallowed():
    #: Settings closed mid-rebind: the next letter typed in a note became the shortcut.
    assert _press(None) == {"taken": False, "keys": "/", "capturing": None}


@needs_node
def test_a_key_on_the_row_being_changed_is_taken():
    assert _press("search") == {"taken": True, "keys": "Z", "capturing": None}
