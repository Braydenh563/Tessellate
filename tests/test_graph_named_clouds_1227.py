"""Source text: which files ask for the clouds; what is drawn and where runs here in node.

The Web says something before it is pointed at (the owner, 2026-12-26: "the default graph still needs some aesthetic
and utility improvement"): each category's cloud wears its name and count, and a big map seen whole also names its
best-connected notes and draws the lines between two categories as one ribbon. A change of look, so it waits behind
"Show new looks": each check here runs with it off and on."""

import json
import re
import subprocess
from pathlib import Path

import pytest

from tests._js_scope import canvas_text

JS = Path(__file__).resolve().parents[1] / "frontend" / "js"

HEAD = """
const calls = [];
const ctx = new Proxy({}, { get: (_, key) => key === 'createLinearGradient' ? () => ({ addColorStop() {} }) : (...args) => calls.push([key, ...args]), set: () => true });
const window = { GraphCanvasKit: { s: { gcTokens: { font: 'x' } }, GC_LABEL_ALL_MAX: 400, GC_LABEL_NARROW_W: 600, gcLabelZoom: () => 0.7,
  gcVisibleAtTime: () => true, gcLabelCut: (text) => text, gcLabelWidth: (text, size) => String(text).length * size * 0.55, gcLodInk: (_, colour) => colour } };
const GC = window.GraphCanvasKit;
const document = { heard: {}, addEventListener(name, run) { this.heard[name] = run; } };
const K = OPT.k ?? 0.4;
const prefs = { get: (key, base) => (key === 'looks-new' && OPT.on ? 'on' : base) };
const graphColourMode = () => OPT.colour ?? 'category';
//: Three round clouds of invented notes, one far stray, a link inside each and links between them.
const N = OPT.n ?? 450, names = ['Work', 'Home', ''], at = [[0, 0], [900, 0], [450, 700]], nodes = [];
for (let i = 0; i < N; i++) {
  const c = i % 3, ring = Math.sqrt(i / N) * 200, turn = i * 2.4;
  nodes.push({ id: i, r: 6, category: names[c], preview: 'Note ' + i, x: at[c][0] + ring * Math.cos(turn), y: at[c][1] + ring * Math.sin(turn) });
}
nodes[N - 3].x = -4000;
const edges = [], adj = new Map(nodes.map((n) => [n.id, new Set()]));
const join = (a, b, link_type) => { edges.push({ source: nodes[a], target: nodes[b], link_type }); adj.get(a).add(b); adj.get(b).add(a); };
for (let i = 3; i < 30; i += 3) join(0, i);
for (let i = 0; i < 24; i += 3) join(i, i + 1);
join(1, 2); join(4, 5, 'contradicts');
const s = { nodes, edges, adj, size: 'full', layoutKind: OPT.layout ?? 'force', dims: { w: OPT.w ?? 1366, h: 768 }, epoch: 1, transform: { k: K }, colourOf: (n) => n.category || 'grey' };
const seat = (hl = { active: false }) => GC.gcSeatGroups({ ctx, s, k: K, hl });
"""


def _run(script: str, **opt):
    code = f"const OPT = {json.dumps(opt)};" + HEAD + (JS / "graph-canvas-groups.js").read_text(encoding="utf-8") + script
    run = subprocess.run(["node", "-e", code], capture_output=True, text=True, timeout=60)
    assert run.returncode == 0, run.stderr[-2000:]
    return json.loads(run.stdout)


SEEN = """
s.topicPlates = [{ kept: true }];
seat(); GC.gcDrawGroupNames(ctx, s, K);
console.log(JSON.stringify({ calls: calls.length, texts: calls.filter((c) => c[0] === 'fillText').map((c) => c[1]),
  rings: calls.filter((c) => c[0] === 'arc').length, ribbons: calls.filter((c) => c[0] === 'quadraticCurveTo').length,
  hidden: edges.filter((e) => GC.gcInRibbon(s, e)).length, kept: s.topicPlates[0].kept ?? false }));"""


@pytest.mark.parametrize("why", [{"on": False}, {"on": True, "colour": "tag"}, {"on": True, "layout": "tree"}])
def test_with_new_looks_off_or_another_layout_or_colour_rule_the_map_is_as_it_was(why) -> None:
    assert _run(SEEN, **why) == {"calls": 0, "texts": [], "rings": 0, "ribbons": 0, "hidden": 0, "kept": True}


def test_a_big_map_seen_whole_names_its_clouds_their_counts_and_their_best_connected_notes() -> None:
    got = _run(SEEN, on=True)
    assert got["texts"][:3] == ["Work", "150", "Most linked: Note 0"]
    assert {"Home", "Unfiled"} <= set(got["texts"]), "notes with no category are named too"
    assert got["rings"] == 2, "Unfiled has no note with two links, so no best-connected one"
    #: Work and Home by eight, Home and Unfiled by one; the contradiction is a warning and stays a line.
    assert (got["ribbons"], got["hidden"]) == (2, 9)


def test_a_small_map_and_a_near_one_keep_every_line_and_note_name() -> None:
    for near in ({"n": 90}, {"k": 1.2}):
        got = _run(SEEN, on=True, **near)
        assert got["texts"][0] == "Work" and not any(t.startswith("Most") for t in got["texts"])
        assert (got["ribbons"], got["hidden"], got["rings"]) == (0, 0, 0), near


def test_a_phone_reads_the_names_and_counts_alone() -> None:
    got = _run(SEEN, on=True, w=360)
    assert got["texts"] and not any(t.startswith("Most") for t in got["texts"])
    assert got["rings"] == 2


def test_the_names_stand_clear_of_each_other_by_their_own_clouds_and_answer_a_press() -> None:
    got = _run(
        """
seat(); const P = s.groupPlates, over = (a, b) => a.left < b.right && b.left < a.right && a.top < b.bottom && b.top < a.bottom;
const mid = (p) => [(p.left + p.right) / 2, (p.top + p.bottom) / 2];
console.log(JSON.stringify({ clash: P.some((p, i) => P.some((q, j) => i < j && over(p, q))),
  far: Math.max(...P.map((p) => Math.hypot(mid(p)[0] - p.cloud.x, mid(p)[1] - p.cloud.y))),
  fit: s.topicPlates.length, pressed: P.map((p) => GC.gcGroupAt(s, ...mid(p)).category), none: GC.gcGroupAt(s, 5000, 5000) }));""",
        on=True,
    )
    assert not got["clash"]
    assert got["far"] < 420, "a name far from its cloud names another; one stray note does not carry it off"
    assert got["fit"] == 3, "the fit keeps the names in view and the notes' own names keep off them"
    assert sorted(got["pressed"]) == ["", "Home", "Work"] and got["none"] is None


def test_a_name_keeps_its_side_while_the_map_is_zoomed() -> None:
    sides = _run(
        """
const seen = [];
for (let k = 0.3; k < 0.6; k += 0.01) { GC.gcSeatGroups({ ctx, s, k, hl: { active: false } }); seen.push(s.groupPlates.map((p) => p.place).join()); }
console.log(JSON.stringify(new Set(seen).size));""",
        on=True,
    )
    assert sides == 1


def test_a_search_or_a_highlight_shows_its_lines_and_a_moved_note_measures_again() -> None:
    got = _run(
        """
seat({ active: true }); const lit = calls.filter((c) => c[0] === 'quadraticCurveTo').length + edges.filter((e) => GC.gcInRibbon(s, e)).length;
seat(); const first = s.groupSet; seat(); const kept = s.groupSet === first; s.epoch = 2; seat();
console.log(JSON.stringify({ lit, kept, again: s.groupSet !== first }));""",
        on=True,
    )
    assert got == {"lit": 0, "kept": True, "again": True}


def test_a_map_still_settling_out_of_sight_measures_nothing() -> None:
    got = _run(
        """
const hidden = (running) => { s.layoutRunning = running; GC.gcSeatGroups({ ctx, s, k: K, hl: { active: false }, unseen: true }); return s.groupPlates?.length ?? 0; };
console.log(JSON.stringify([hidden(true), Boolean(s.groupSet), hidden(false)]));""",
        on=True,
    )
    assert got == [0, False, 3], "at rest it is seated before it shows, for the first fit"


def test_the_switch_in_settings_turns_the_look_on_and_off_and_travels_with_the_settings() -> None:
    wired = (JS / "settings-controls-appearance.js").read_text(encoding="utf-8")
    body = re.search(r'wire\("looks-new-toggle"\)\.addEventListener\("change", (\(e\) => \{.*?\n  \})\);', wired, re.S).group(1)
    code = f"""const kept = {{}}, said = []; const prefs = {{ set: (k, v) => (kept[k] = v), remove: (k) => delete kept[k] }};
const document = {{ dispatchEvent: (e) => said.push(e.type) }};
const press = {body};
press({{ target: {{ checked: true }} }}); const on = {{ ...kept }};
press({{ target: {{ checked: false }} }}); console.log(JSON.stringify([on, kept, said]));"""
    run = subprocess.run(["node", "-e", code], capture_output=True, text=True, timeout=60)
    assert run.returncode == 0, run.stderr
    assert json.loads(run.stdout) == [{"looks-new": "on"}, {}, ["looks-new", "looks-new"]]
    assert '"looks-new",' in (JS / "ai-tools.js").read_text(encoding="utf-8")
    assert 'key: "looks-new", id: "looks-new-toggle"' in (JS / "settings-rows.js").read_text(encoding="utf-8")
    assert 'id="looks-new-toggle"' in (JS.parent / "surfaces" / "settings.html").read_text(encoding="utf-8")


def test_a_map_already_open_is_drawn_again_and_framed_unless_the_person_moved_it() -> None:
    got = _run(
        """
const did = []; const afterFrames = (run) => run(); window.graphFitWhole = () => did.push("fit"); GC.gcRequestDraw = () => did.push("draw");
const press = () => { document.heard["looks-new"](); return did.splice(0); };
GC.gcTab = { nodes: [] }; const unmade = press();
GC.gcTab = s; const open = press(); s.userZoomed = true;
console.log(JSON.stringify([unmade, open, press()]));""",
        on=True,
    )
    assert got == [[], ["draw", "fit"], ["draw"]]


def test_the_frame_the_press_and_the_fit_all_ask_for_the_clouds() -> None:
    text = canvas_text()
    assert text.count("gcSeatGroups(f);") == 2, "a hidden frame seats them too, or the first fit leaves one under the bar"
    assert "return gcGroupAt(s, x, y);" in text
    render = (JS / "graph-render.js").read_text(encoding="utf-8")
    assert render.count("GraphCanvasKit.gcGroupsOn(") == 2, "a phone opens on the whole map, not on its densest part"
