"""L-chat-2425: the actions under a message are one Tab stop (a toolbar with a roving tabindex).

The keys and the one-stop invariant run in node against the app's one roving helper (`wireToolbarRoving`,
documents-mermaid.js); the live count is 72 Tab stops before, 16 after, on a thread of 8 questions and answers."""

from __future__ import annotations

import json
import shutil
import subprocess

import pytest

from tests._app_js import script_file_text

FAKE = """
const document = { body: {}, activeElement: null };
document.activeElement = document.body;
function el(name, { menu = false } = {}) {
  return { name, tagName: "BUTTON", tabIndex: 0, disabled: false, getClientRects: () => [1],
    closest: (sel) => (menu && sel === ".action-menu" ? { menu: true } : null),
    focus() { document.activeElement = this; bar.fire("focusin", { target: this }); } };
}
const bar = { kids: [], heard: {},
  querySelectorAll() { return this.kids; },
  addEventListener(type, fn) { this.heard[type] = fn; },
  fire(type, event) { this.heard[type]?.(event); },
  contains(node) { return this.kids.includes(node) || Boolean(node?.menu); },
};
const key = (name) => bar.fire("keydown", { key: name, target: document.activeElement, preventDefault() {} });
const stops = () => bar.kids.filter((k) => k.tabIndex === 0).map((k) => k.name);
"""


def _run(body: str) -> dict:
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    source = script_file_text("documents-mermaid.js")
    start = source.index("  function wireToolbarRoving(bar) {")
    helper = source[start : source.index("\n  }\n", start) + 5]
    script = f"{FAKE}\n{helper}\n{body}"
    out = subprocess.run([node, "-e", script], capture_output=True, text=True, timeout=30, check=True).stdout
    return json.loads(out)


def test_one_stop_and_left_right_home_end_move_it():
    got = _run("""
bar.kids = [el("copy"), el("again"), el("more")];
wireToolbarRoving(bar);
const first = stops();
bar.kids[0].focus();
const walk = ["ArrowRight", "End", "ArrowLeft", "Home"].map((k) => { key(k); return document.activeElement.name; });
console.log(JSON.stringify({ first, walk, last: stops() }));
""")
    assert got == {"first": ["copy"], "walk": ["again", "more", "again", "copy"], "last": ["copy"]}


def test_a_button_that_arrives_late_joins_the_one_stop():
    """A late button still has the default tabindex; Tab or Shift+Tab into the row lands on one button, and
    that focus takes the stop from every other."""
    got = _run("""
bar.kids = [el("copy"), el("again")];
wireToolbarRoving(bar);
bar.kids.push(el("late"));
bar.kids[2].focus();
const joined = stops();
key("ArrowLeft");
console.log(JSON.stringify({ joined, at: document.activeElement.name, after: stops() }));
""")
    assert got == {"joined": ["late"], "at": "again", "after": ["again"]}


def test_a_menus_own_rows_are_not_the_toolbars():
    got = _run("""
bar.kids = [el("more"), el("row", { menu: true })];
wireToolbarRoving(bar);
document.activeElement = bar.kids[1];
key("ArrowRight");
console.log(JSON.stringify({ at: document.activeElement.name, row: bar.kids[1].tabIndex }));
""")
    assert got == {"at": "row", "row": 0}


def test_every_message_action_row_is_a_toolbar():
    src = script_file_text("answer-kit.js")
    body = src[src.index("function chatMessageActions(") : src.index("function metaItem(")]
    assert 'row.setAttribute("role", "toolbar")' in body and 'row.setAttribute("aria-label", "Message actions")' in body
    assert 'lazyScript("/js/documents-mermaid.js")' in body and "wireToolbarRoving(row)" in body
    #: A hovered message's row is not something a companion stands on as a toolbar.
    assert "[role='toolbar']:not(.msg-actions)" in script_file_text("avatars-shape.js")
