"""Source text: lifts the shipped function out of its file to run it in node, because the page code needs a browser.

Tab from a note's card on the map passes what the card covers (WCAG 2.4.11, L-graph-2800).

At 1000 by 513 Tab after the card's last control landed on Zoom out, drawn under the card; on a phone it landed on
the key's buttons under the sheet. The shipped function runs here over a small stand-in for the page.
"""

import json
import subprocess
from pathlib import Path

CARD_JS = Path(__file__).resolve().parents[1] / "frontend" / "js" / "graph-canvas-card.js"


def run(body: str):
    source = CARD_JS.read_text(encoding="utf-8")
    start = source.index("  function gcTabPastCovered(event) {")
    code = source[start : source.index("\n  }\n", start) + 5]
    script = f"""
const later = [];
const setTimeout = (fn) => later.push(fn);
//: Every control is a 10px square at `x`; the card covers x from 100 on.
const make = (name, x, tabIndex, strip = null) => ({{ name, x, tabIndex, strip, inert: false, shown: true,
  getBoundingClientRect: () => ({{ left: x, top: 0, width: 10, height: 10 }}), checkVisibility() {{ return this.shown; }},
  contains(other) {{ return other === this; }}, closest(sel) {{ return sel === "[inert]" ? (this.inert ? this : null) : strip; }},
  get parentElement() {{ return strip; }} }});
const strip = {{ children: [] }};
const out = make("out", 120, 0, strip), fit = make("fit", 130, -1, strip), full = make("full", 80, -1, strip);
strip.children.push(out, fit, full);
const key = make("key", 140, 0), search = make("search", 10, 0), inside = make("inside", 150, 0);
const card = {{ shown: true, checkVisibility() {{ return this.shown; }}, contains: (el) => el === card || el === inside }};
const box = {{ ...make("box", 140, 0), contains: () => true }};
const all = [search, box, inside, key, out, fit, full];
const document = {{ activeElement: inside, elementFromPoint: (x) => (card.shown && x >= 100 ? card : box) }};
const $ = (id) => ({{ "graph-popup": card, "graph-card": {{ querySelectorAll: () => all }} }})[id] || null;
{code}
const inert = () => all.filter((el) => el.inert).map((el) => el.name);
console.log(JSON.stringify((() => {{ {body} }})()));
"""
    done = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


def test_tab_passes_the_covered_controls_and_leaves_nothing_dead():
    now, lent, after, stops = run(
        'gcTabPastCovered({ key: "Tab" }); const now = inert(), lent = full.tabIndex;'
        " document.activeElement = search; later.forEach((fn) => fn()); return [now, lent, inert(), [out.tabIndex, full.tabIndex]];"
    )
    assert now == ["key", "out"], "the box that holds the card, and the card's own controls, stay"
    assert lent == 0, "a strip with one stop lends it to the first button that shows"
    assert after == [] and stops == [0, -1]


def test_the_strip_keeps_the_stop_it_was_reached_at():
    assert run('gcTabPastCovered({ key: "Tab" }); document.activeElement = full; later.forEach((fn) => fn()); return full.tabIndex;') == 0


def test_no_card_or_another_key_changes_nothing():
    assert run('gcTabPastCovered({ key: "a" }); const typed = inert(); card.shown = false; gcTabPastCovered({ key: "Tab" }); return [typed, inert(), later.length];') == [[], [], 0]
