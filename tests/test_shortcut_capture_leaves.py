"""Source text: the one capture function is cut out of the shipped JS and run in node with a fake key press."""

import json
import shutil
import subprocess

import pytest

from tests._app_js import app_js_text

needs_node = pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")


def _press(row: str | None, key: str = "z", combo: str = "Z", whole: bool = False) -> dict:
    """A "z" (or `key`) while Search is being rebound, typed with focus in `row`'s key chip, or in no chip."""
    src = app_js_text()
    start = src.index("function captureShortcutKey(")
    body = src[start : src.index("\n}\n", src.index("function setShortcutKeys(")) + 2]
    chip = "null" if row is None else f"{{closest: () => ({{dataset: {{shortcut: {json.dumps(row)}}}}})}}"
    script = (
        "let capturingShortcut = 'search';"
        "const shortcuts = {search: {keys: '/', label: 'Search'}}, DEFAULT_SHORTCUTS = {search: {keys: '/'}};"
        f"const comboFromEvent = () => {json.dumps(combo)};"
        "let said = ''; const setShortcutStatus = (text) => { said = text; };"
        "const saveShortcutOverrides = () => {}, setShortcutStatusError = () => {}, renderShortcutList = () => {}, chordLabel = (c) => c;"
        f"{body}\nconst chip = {chip};"
        f"const taken = captureShortcutKey({{key: {json.dumps(key)}, target: {{closest: () => chip}}}});"
        "process.stdout.write(JSON.stringify({taken, keys: shortcuts.search.keys, capturing: capturingShortcut, said}));"
    )
    run = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True)
    got = json.loads(run.stdout)
    return got if whole else {k: v for k, v in got.items() if k != "said"}


@needs_node
def test_a_key_typed_after_leaving_the_row_is_not_swallowed():
    #: Settings closed mid-rebind: the next letter typed in a note became the shortcut.
    assert _press(None) == {"taken": False, "keys": "/", "capturing": None}


@needs_node
def test_a_key_on_the_row_being_changed_is_taken():
    assert _press("search") == {"taken": True, "keys": "Z", "capturing": None}


@needs_node
def test_tab_leaves_the_row_and_is_never_a_shortcut():
    #: Shift+Tab was taken as the new keys, so the keyboard had no way back out of the list.
    assert _press("search", "Tab") == {"taken": False, "keys": "/", "capturing": None}


@needs_node
def test_a_key_the_browser_or_windows_keeps_is_refused():
    #: Bound to one of these the action could never be pressed: it never reaches the page.
    for combo in ("Ctrl+W", "Alt+F4", "Ctrl+Shift+T"):
        assert _press("search", combo[-1], combo) == {"taken": True, "keys": "/", "capturing": "search"}, combo


def _said(key: str, combo: str) -> tuple[str, str]:
    """The keys Search has after `combo`, and what the list said of it."""
    got = _press("search", key, combo, whole=True)
    return got["keys"], got["said"]


@needs_node
def test_a_key_with_another_use_is_set_and_says_what_that_costs():
    """L-general-4652: a bare letter and F5 were taken with "Set to A." and no more."""
    keys, said = _said("a", "A")
    assert keys == "A" and "not typing" in said
    keys, said = _said("F5", "F5")
    assert keys == "F5" and "reload" in said
    keys, said = _said("j", "Ctrl+Alt+J")
    assert keys == "Ctrl+Alt+J" and said == "Set to Ctrl+Alt+J."


@needs_node
def test_a_key_that_would_do_nothing_or_break_the_app_is_refused():
    """Shift with a letter is a capital, which no handler answers; Enter, Space and the arrows press and move; M and T
    begin the jump between pages."""
    for key, combo in (("Enter", "Enter"), (" ", "Space"), ("ArrowDown", "ArrowDown"), ("A", "Shift+A"), ("F2", "Shift+F2"), ("m", "M"), ("t", "T")):
        keys, said = _said(key, combo)
        assert keys == "/" and said and not said.startswith("Set to"), combo


@needs_node
def test_a_sign_typed_with_shift_is_that_sign():
    #: "?" is Shift and the slash key: kept as "Shift+?" it never ran, since only a key with no plus in it is read alone.
    assert _said("?", "Shift+?")[0] == "?"


@needs_node
def test_a_redrawn_list_keeps_the_focus_on_its_row():
    #: Each redraw replaced the focused button, and the focus fell to the page after a set, a removal, a reset or Escape.
    src = app_js_text()
    start = src.index("function renderShortcutList() {")
    body = src[start : src.index("\n}\n", start) + 2]
    script = (
        "const said = [], list = {querySelector: (q) => ({focus: () => said.push(q)})}, SHORTCUT_LIST_IDS = ['one'], $ = () => list;"
        "const buildShortcutList = () => { document.activeElement = null; }, renderChordShortcutRows = () => {}, renderFixedKeys = () => {};"
        "const document = {querySelectorAll: () => [], activeElement: {closest: () => ({dataset: {shortcut: 'search'}})}};"
        f"{body}\nrenderShortcutList(); renderShortcutList(); process.stdout.write(JSON.stringify(said));"
    )
    run = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True)
    assert json.loads(run.stdout) == ['[data-shortcut="search"] .shortcut-key']
