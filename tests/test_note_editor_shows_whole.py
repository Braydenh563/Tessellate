"""Source text: the growth and the scroll need a layout; the real function runs in node against stubs.

Audit 1222 (b3): the formatting bar sat on top of Cancel and Save changes.

The list scrolled to the edit form one frame after it was drawn, while its editor was still mounting and had no
height, so the card then grew past the window and its stuck foot covered the bar (1440x900: 19px; 1024x768: all
of it). The scroll now follows the row while it grows."""

from __future__ import annotations

import json
import shutil
import subprocess

import pytest

from tests._app_js import app_js_text, frontend_text


def test_an_opened_editor_is_scrolled_to_again_when_it_grows():
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    js = frontend_text("capture-ask-more.js")
    fn = js[js.index("function scrollEditingEntryIntoView(") :]
    fn = fn[: fn.index("\n}\n") + 2]
    menus = frontend_text("menus.js")
    scrolls = menus[menus.index("nearestScrollParent.scrolls =") :].split("\n", 1)[0]
    script = f"""
let grow;
const observeSize = (el, job) => {{ grow = job.write; grow(); }};
observeSize.stop = () => {{}};
const setTimeout = () => {{}};
const whenRowStill = () => {{}};
const list = {{ scrollHeight: 2000, clientHeight: 700, scrollTop: 0, parentElement: null, getBoundingClientRect: () => ({{ top: 50 }}) }};
const li = {{ parentElement: list, offsetHeight: 80, getBoundingClientRect: () => ({{ top: 300 - list.scrollTop }}) }};
const document = {{ body: {{}} }};
const nearestScrollParent = {{}};
{scrolls}
const getComputedStyle = () => ({{ overflowY: "auto" }});
const noteRowFor = () => li;
{fn}
scrollEditingEntryIntoView(1);
const before = list.scrollTop;
li.offsetHeight = 600;
grow();
console.log(JSON.stringify([before, list.scrollTop]));
"""
    out = subprocess.run([node, "-e", script], capture_output=True, text=True, timeout=30, check=True).stdout
    #: Short, it was already in view; grown to 600 its foot is 8px clear of the list's: 300 + 600 - 750 + 8.
    assert json.loads(out) == [0, 158]


def test_the_back_to_top_button_keeps_off_an_open_editors_save():
    """Audit 1222 (b3): at 720x450 a corner of Save changes was under the round button."""
    js = app_js_text()
    scopes = js[js.index("const FORM_PRIMARY_SCOPE_CLASSES") :]
    assert '"note-edit-foot"' in scopes[: scopes.index(";")]
