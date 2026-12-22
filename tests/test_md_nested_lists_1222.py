"""Source text: lifts `renderMarkdown.lists` out of navigation.js into node with a small DOM, because the page code needs a browser; the asserts are on the lists it builds.

A list inside a list was drawn flat: a point under "1." became the next step and took its number ("1. a / 1. x / 2. b"
read 1, 2, 3), in notes, documents, answers and exports alike.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

JS = Path(__file__).resolve().parents[1] / "frontend" / "js"

pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")

DOM = r"""
class El {
  constructor(tag) { this.tagName = tag.toUpperCase(); this.kids = []; this.className = ""; }
  append(...nodes) { this.kids.push(...nodes); }
  appendChild(node) { this.kids.push(node); return node; }
  get children() { return this.kids.filter((k) => k instanceof El); }
  get childElementCount() { return this.children.length; }
  get lastElementChild() { return this.children.at(-1) ?? null; }
}
const document = { createElement: (tag) => new El(tag) };
const appendInline = (el, text) => el.append(text);
const renderMarkdown = {};
const show = (n) => typeof n === "string" ? n : n.tagName === "BR" ? "/" :
  n.tagName === "LI" ? n.kids.map(show).join("") : `(${n.tagName === "OL" ? n.start ?? 1 : "*"} ${n.kids.map(show).join(", ")})`;
// The renderer's loop, for lines that are only lists: join or start again, then the item or more of the last one.
const draw = (text) => {
  const lists = renderMarkdown.lists(), out = [];
  const close = () => { if (lists.open[0]) out.push(lists.open[0].el); lists.open.length = 0; };
  const lines = text.split("\n");
  lines.forEach((line, i) => {
    if (!line.trim()) {
      const next = lines.slice(i).find((l) => l.trim());
      if (next === undefined || !lists.joins(lists.item(next))) close();
      return;
    }
    const entry = lists.item(line);
    if (!entry) { if (!lists.more(line)) { close(); out.push(line); } return; }
    if (!lists.joins(entry)) close();
    const li = document.createElement("li");
    li.append(entry.text);
    lists.listFor(entry).appendChild(li);
  });
  close();
  return out.map(show).join(" ");
};
"""


def _between(text: str, start: str, end: str) -> str:
    begin = text.index(start)
    return text[begin : text.index(end, begin)]


@pytest.fixture(scope="module")
def draw():
    lists = _between((JS / "navigation.js").read_text(encoding="utf-8"), "renderMarkdown.lists = ", "\n// --- tabs (Wave A)")
    parser = _between((JS / "markdown.js").read_text(encoding="utf-8"), "// MD-LISTS-BEGIN", "// MD-LISTS-END")

    def run(text: str) -> str:
        script = f"{parser}\n{DOM}\n{lists}\nconsole.log(draw({json.dumps(text)}));"
        done = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30)
        assert done.returncode == 0, done.stderr
        return done.stdout.strip()

    return run


@pytest.mark.parametrize(
    ("text", "drawn"),
    [
        ("1. a\n   - x\n   - y\n2. b", "(1 a(* x, y), b)"),  # a point does not take the step's number
        ("1. a\n   1. x\n   2. y\n2. b\n   1. z", "(1 a(1 x, y), b(1 z))"),  # each inner list starts again
        ("- a\n  - b\n    - c\n- d", "(* a(* b(* c)), d)"),
        ("- a\n    - b\n  - c\n- d", "(* a(* b, c), d)"),  # a sloppy outdent still lands under its parent
        ("- a\n\t- b", "(* a(* b))"),
        ("- a\n - b", "(* a, b)"),  # one space is not a level
        ("1. a\n\n   - x\n\n2. b", "(1 a(* x), b)"),  # blank lines between
        ("- a\n  1. x\n  - y", "(* a(1 x)(* y))"),  # another marker, another list, same item
        ("- a\n* b", "(* a) (* b)"),
        ("3. a\n   more of a\n4. b", "(3 a/more of a, b)"),  # a line under an item stays in it
        ("- a\n  - b\n  more of b\n- c", "(* a(* b)more of b, c)"),
        ("    - a\n- b", "(* a, b)"),  # the first item may be the deepest
        ("- a\n\nWords", "(* a) Words"),
    ],
)
def test_an_indented_item_goes_in_a_list_of_its_own(draw, text, drawn):
    """Runs the lifted code: a real DOM would need a browser."""
    assert draw(text) == drawn
