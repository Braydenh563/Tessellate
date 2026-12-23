"""Source text: what the card shows is measured in the app; the rules under it are CSS and the lazy bundle's order, with no browser in the suite.

The foot of the graph's card is the note's own properties table (owner, 2026-12-22).

Measured before, at 1000x513: a filled topic badge 24px high with a loose pencil at 28, a bordered box 37px high
holding the tag's word, and a button at 32, on two rows, the last one cut 15px short by the dock. After: one label
column, one value column, every row 24px (44 under a finger), nothing cut.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from tests._app_js import index_html_text, with_pieces
from tests._help_text import help_chat_text

ROOT = Path(__file__).resolve().parent.parent
JS = ROOT / "frontend" / "js"
GRAPH = with_pieces("graph.js")
LATE = (JS / "note-cards-late.js").read_text(encoding="utf-8")
GRAPH_CSS = (ROOT / "frontend" / "css" / "graph-lazy.css").read_text(encoding="utf-8")
CARD_CSS = (ROOT / "frontend" / "css" / "03-dashboard-widgets.css").read_text(encoding="utf-8")

DOM = r"""
class El {
  constructor(tag) { this.tag = tag; this.children = []; this.on = {}; this.dataset = {}; this.attrs = {}; this.value = ""; this.className = ""; this.words = "";
    const el = this;
    this.classList = { list: () => el.className.split(" ").filter(Boolean), contains(c) { return this.list().includes(c); }, add(c) { if (!this.contains(c)) el.className = [...this.list(), c].join(" "); }, remove(c) { el.className = this.list().filter((x) => x !== c).join(" "); }, toggle(c, on) { (on ?? !this.contains(c)) ? this.add(c) : this.remove(c); } }; }
  append(...kids) { for (const k of kids) { k.parent = this; this.children.push(k); } }
  insertBefore(kid, at) { kid.parent = this; this.children.splice(this.children.indexOf(at), 0, kid); }
  remove() { this.parent.children = this.parent.children.filter((c) => c !== this); }
  querySelectorAll(sel) { return this.children.filter((c) => c.classList.contains(sel.slice(1))); }
  addEventListener(type, run) { (this.on[type] ||= []).push(run); }
  fire(type, event = {}) { const e = { type, preventDefault() { e.held = true; }, stopPropagation() { e.stopped = true; }, ...event }; for (const run of this.on[type] || []) run(e); return e; }
  setAttribute(k, v) { this.attrs[k] = v; }
  focus() { El.active = this; }
  set textContent(v) { this.words = v; }
  get textContent() { return this.words + this.children.map((c) => c.textContent).join(""); }
}
const document = { createElement: (tag) => new El(tag) };
const restoreFocusTo = { giving: false };
const setLabel = (el, text) => { el.words = text; };
const smallButton = (text, title, run) => { const b = new El("button"); b.words = text; b.title = title; b.on.click = [run]; return b; };
const chip = (text, cls, run) => { const c = new El("span"); c.className = `chip ${cls}`; c.words = text; if (run) c.on.click = [run]; return c; };
"""


def _fn(text: str, name: str) -> str:
    start = re.search(rf"(?m)^(async )?function {name}\(", text).start()
    return text[start : text.index("\n}\n", start) + 3]


def _run(body: str) -> dict:
    node = shutil.which("node")
    if not node:
        pytest.skip("needs node")
    run = subprocess.run([node, "-e", "\n".join([DOM, _fn(LATE + "\n", "tagChipsField"), body])], capture_output=True, text=True, timeout=60)
    assert run.returncode == 0, run.stderr
    return json.loads(run.stdout)


def test_a_tag_opens_by_its_word_goes_by_its_x_and_comes_by_the_plus() -> None:
    out = _run(
        """
        const store = { value: "garden, music" }, log = [];
        const f = tagChipsField(store, { plus: true, changed: () => log.push(store.value), open: (t) => log.push("open " + t), done: () => log.push("done") });
        const plus = f.field.children.find((c) => c.classList.contains("tag-field-plus"));
        const waits = f.input.classList.contains("hidden");
        const [words, drop] = f.field.querySelectorAll(".chip")[0].children;
        words.fire("click"); drop.fire("click");
        plus.fire("click");
        const opened = !f.input.classList.contains("hidden") && plus.classList.contains("hidden") && El.active === f.input;
        f.input.value = "#river"; f.input.fire("keydown", { key: "Enter" });
        const held = f.input.heldTags();
        f.input.fire("keydown", { key: "Enter" });
        f.input.value = "half"; const esc = f.input.fire("keydown", { key: "Escape" });
        console.log(JSON.stringify({ log, waits, opened, held, esc: [esc.stopped, f.input.value, El.active === plus], chips: f.field.querySelectorAll(".chip").map((c) => c.textContent), buttons: [words.tag, drop.tag, drop.attrs["aria-label"]] }));
        """
    )
    assert out["waits"] and out["opened"]
    assert out["log"] == ["open garden", "music", "music, river", "done"]
    assert out["held"] == ["music", "river"], "the list of used tags leaves out the ones already on the note"
    assert out["esc"] == [True, "", True], "Escape shuts the field, not the card, and gives the focus back"
    assert out["chips"] == ["#music", "#river"]
    assert out["buttons"] == ["button", "button", "Remove tag garden"], "two buttons side by side, never one in another"


def test_the_edit_form_keeps_its_own_ways() -> None:
    """Without `open` a press on the chip removes it; a comma commits; Backspace in the empty field takes the last."""
    out = _run(
        """
        const store = { value: "garden" }, log = [];
        const f = tagChipsField(store, { changed: () => log.push(store.value), typed: () => log.push("typed") });
        f.input.value = "river, "; f.input.fire("input");
        f.field.querySelectorAll(".chip")[0].fire("click");
        f.input.fire("keydown", { key: "Backspace" });
        console.log(JSON.stringify({ log, waits: f.input.classList.contains("hidden") }));
        """
    )
    assert out == {"log": ["typed", "garden, river", "river", ""], "waits": False}
    assert "tagChipsField(tagsInput, {" in (JS / "note-edit-panels.js").read_text(encoding="utf-8")
    assert "input.heldTags?.()" in (JS / "tag-suggest.js").read_text(encoding="utf-8")


def test_the_card_is_one_table_with_add_property_last() -> None:
    popup = index_html_text()
    popup = popup[popup.index('<div id="graph-popup"') : popup.index('<div id="graph-new"')]
    order = [popup.index(x) for x in ('<dl id="graph-popup-props" class="note-props">', "<dt>Tags</dt>", 'id="graph-popup-tagrow"', ">Topic</dt>", 'id="graph-popup-topic"', 'id="graph-popup-addprop"')]
    assert order == sorted(order)
    assert '<input id="graph-popup-tags" type="hidden">' in popup, "the comma string the save reads is no field"
    props = _fn(GRAPH, "renderGraphPopupProps")
    entry = (JS / "entry-card.js").read_text(encoding="utf-8")
    assert "notePropRows(table," in props and "notePropRows(table, props," in entry, "one builder, so every card's table is the same"
    assert "tagChipsField(store, {" in props and "saveGraphPopup()" in props


def test_a_topic_that_says_a_tag_has_no_row() -> None:
    body = _fn(GRAPH, "renderGraphPopupTopic")
    assert "if (topicRepeatsTag(topic.name, entry.tags)) return;" in body, "the note card's own rule"
    assert body.index("topicRepeatsTag") < body.index("show(true);")


def test_every_row_is_one_height_and_none_is_cut() -> None:
    def rule(css: str, selector: str) -> str:
        at = css.index("\n" + selector + " {")
        return css[at : css.index("}", at)]

    height = re.search(r"line-height: (var\(--control-h[\w-]*\))", rule(CARD_CSS, ".note-props")).group(1)
    assert f"min-height: {height}" in rule(CARD_CSS, ".note-props dd")
    about = GRAPH_CSS[GRAPH_CSS.index("\n.graph-popup-about {") :]
    assert f"  min-height: {height};\n  height: {height};" in about
    coarse = about[about.index("@media (pointer: coarse)") :]
    #: The first rule of that block, whole: its selectors are listed one each (the style-list ratchet).
    floor = coarse[: coarse.index("\n  }\n")]
    assert floor.count("{") == 2 and "min-height: var(--target-min);\n    height: var(--target-min);" in floor
    out = _run(
        _fn(GRAPH, "graphPopupCap")
        + "console.log(JSON.stringify([graphPopupCap(430, false, 330), graphPopupCap(430, false, 900), graphPopupCap(430, false)]));"
    )
    #: A longer note had 280 here: at 1000x513 that showed 127 of its 305px, so it has 420 of any room that holds it (L-graph-2801).
    assert out == [330, 414, 280], "a short note's card is shown whole; a longer one takes the room up to 420; no height known, the floor"


def test_the_card_takes_the_side_that_hides_fewest_of_a_row() -> None:
    """Timeline, Arc and Subway stand notes in rows with their names: the card opened over a row's last ones."""
    out = _run(
        """
        const panel = { classList: { toggle() {} } }, $ = (id) => (id === "graph-popup" ? panel : null);
        let graphPopupId = 1;
        const nodes = Array.from({ length: 10 }, (_, i) => ({ id: i, x: 100 + i * 80, y: 400, r: 5 }));
        const gcTab = { size: "full", byId: new Map(nodes.map((n) => [n.id, n])), nodes, labelBoxes: nodes.map((n) => ({ left: n.x, right: n.x + 60, top: 410, bottom: 470 })), tree: { rowNames: "slant" }, transform: { k: 1, x: 0, y: 0 }, canvas: { getBoundingClientRect: () => ({ left: 0, top: 0 }) } };
        """
        + _fn(GRAPH, "graphPopupFollowSpot")
        + """
        const size = { width: 300, height: 200 }, box = { left: 0, top: 0, width: 1000 };
        const row = graphPopupFollowSpot(box, 600, size, 0); gcTab.tree = null;
        console.log(JSON.stringify([row, graphPopupFollowSpot(box, 600, size, 0)]));
        """
    )
    row, free = out
    assert row["top"] + 200 <= 395, "over the row"
    assert free["left"] > 180, "every other layout keeps the right of the dot first"


def test_the_guide_says_what_the_card_shows() -> None:
    text = help_chat_text()
    assert "Add property under them" in text and "Edit beside its Properties heading" not in text


def test_the_keyboard_goes_back_to_the_pencil_after_a_rename() -> None:
    """Escape in the name's field left the focus on the page's body: the field was removed with it."""
    code = (ROOT / "frontend/js/graph-canvas-regions.js").read_text(encoding="utf-8")
    finish = code[code.index("const finish = async (save)") :]
    assert finish.index("const held = ") < finish.index("field.remove();") < finish.index("if (held) tools?.focus();")
