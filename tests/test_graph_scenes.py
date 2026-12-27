"""Islands, City, Spiral and Ocean: each says something true of the notebook, run in node (graph-3d-places.js).

Source text: the last test reads the picker and the layout list, which must name the same scenes.
"""

import json
import re
import subprocess

import pytest
from tests._app_js import index_html_text
from tests.test_graph_3d import JS, NODE, NOTES, needs_node

SCENES = ("islands", "city", "spiral", "ocean")
MORE = """
const NOW = 1.7e12;
function told(n) {
  return notes(n).map((note, i) => ({ ...note, links: i % 5 ? note.links + 1 : 0, words: 10 + ((i * 37) % 600), at2: NOW - ((i * 29) % 400) * DAY }));
}
const clockOptions = () => ({});
const make = (kind, list, pairs = []) => S[kind](list, pairs, NOW);
const y = (scene, i) => scene.at[i * 3 + 1];
"""


def _run(body: str):
    files = [(JS / f"graph-3d-{name}.js").read_text(encoding="utf-8") for name in ("shape", "places")]
    script = "\n".join(["globalThis.window = globalThis;", *files, NOTES, MORE, body])
    return json.loads(subprocess.run([NODE, "-e", script], capture_output=True, text=True, check=True).stdout)


@needs_node
@pytest.mark.parametrize("kind", SCENES)
@pytest.mark.parametrize("many", [0, 1, 2, 40, 500])
def test_every_note_stands_somewhere_of_its_own_and_twice_the_same(kind, many):
    out = _run(f"""
const [a, b] = [make("{kind}", told({many})), make("{kind}", told({many}))];
const spots = new Set(Array.from({{ length: {many} }}, (_, i) => spot(a.at, i).map((v) => v.toFixed(4)).join()));
const all = [...a.at, ...(a.faces?.pos || []), ...(a.points?.pos || [])];
console.log(JSON.stringify({{ spots: spots.size, sound: all.every(Number.isFinite), far: Math.max(0, ...a.at.map(Math.abs)),
  same: String(a.at) === String(b.at) }}));""")
    assert out["spots"] == many and out["sound"] and out["same"]
    assert out["far"] < 2


@needs_node
def test_on_the_islands_the_best_linked_note_stands_highest_and_an_unlinked_one_is_at_sea():
    out = _run("""
const list = told(200); const scene = make("islands", list);
const own = list.map((n, i) => ({ ...n, i })).filter((n) => n.category === "C0");
const best = own.reduce((a, b) => (b.links > a.links ? b : a));
console.log(JSON.stringify({ top: y(scene, best.i), rest: Math.max(...own.filter((n) => n !== best).map((n) => y(scene, n.i))),
  sea: Math.max(...own.filter((n) => !n.links).map((n) => y(scene, n.i))), dry: Math.min(...own.filter((n) => n.links).map((n) => y(scene, n.i))) }));""")
    assert out["top"] >= out["rest"]
    assert out["sea"] < out["dry"]


@needs_node
def test_in_the_city_a_longer_note_is_taller_and_a_fresh_one_has_more_windows_lit():
    out = _run("""
const list = told(60); const scene = make("city", list);
const order = list.map((n, i) => [n.words, y(scene, i)]).sort((a, b) => a[0] - b[0]);
const lit = (days) => make("city", [{ id: "1", category: "", links: 0, at: NOW, words: 500, at2: NOW - days * DAY }]).points.size.length;
console.log(JSON.stringify({ rising: order.every((p, i) => !i || p[1] >= order[i - 1][1]), lit: [lit(0), lit(40), lit(900)] }));""")
    assert out["rising"]
    assert out["lit"][0] > out["lit"][1] > out["lit"][2] == 0


@needs_node
def test_on_the_spiral_the_same_day_of_the_month_stands_in_line_and_later_is_higher():
    out = _run("""
const day = (m) => +new Date(2026, m, 9, 12);
const list = [0, 1, 2, 3, 4, 7].map((m, i) => ({ id: String(i), category: "", links: 0, at: day(m), at2: day(m), words: 1 }));
const scene = make("spiral", list);
const angles = list.map((_, i) => Math.atan2(scene.at[i * 3], scene.at[i * 3 + 2]));
console.log(JSON.stringify({ turn: scene.stair, wide: Math.max(...angles) - Math.min(...angles), up: list.every((_, i) => !i || y(scene, i) > y(scene, i - 1)) }));""")
    assert out["turn"] == "month" and out["up"]
    assert out["wide"] < 0.25


@needs_node
def test_in_the_ocean_a_note_sinks_the_longer_it_is_left():
    out = _run("""
const list = told(80); const scene = make("ocean", list);
const order = list.map((n, i) => [n.at2, y(scene, i)]).sort((a, b) => b[0] - a[0]);
console.log(JSON.stringify(order.every((p, i) => !i || p[1] <= order[i - 1][1] + 0.021)));""")
    assert out


def test_the_picker_and_the_map_name_the_same_scenes_apart_from_the_layouts():
    page = index_html_text()
    group = page[page.index('<optgroup label="Scenes"') :]
    offered = re.findall(r'<option value="(\w+)"', group[: group.index("</optgroup>")])
    known = re.search(r"graphLayout\.scenes = (\[.*?\]);", (JS / "graph-layout.js").read_text(encoding="utf-8")).group(1)
    assert offered == json.loads(known) == ["galaxy", "brain", *SCENES]


@needs_node
def test_a_frame_that_began_before_the_hover_still_draws_its_lights():
    """A frame's clock is a little behind the pointer event it draws: the lights stepped off the end of their link."""
    files = [(JS / name).read_text(encoding="utf-8") for name in ("graph-3d-shape.js", "graph-3d-places.js", "graph-3d.js")]
    stub = """
    globalThis.window = globalThis;
    const any = new Proxy(function () {}, { get: (_, k) => (k === Symbol.toPrimitive ? () => 0 : any), apply: () => any });
    globalThis.GraphCanvasKit = { gcTab: any, s: { gcTokens: { ink: "#000" } }, gcStill: () => false, gcRequestDraw() {} };
    globalThis.gcLayouts = {};
    globalThis.document = any;
    """
    body = """
    const at = Float32Array.from([0, 0, 0, 1, 0, 0]);
    const [a, b] = [{ id: 1, _i3: 0 }, { id: 2, _i3: 1 }];
    let drawn = 0;
    const ctx = { beginPath() {}, arc: (x) => { drawn += Number.isFinite(x); }, fill() {} };
    const eye = { see(x, y, z, out) { out[0] = x; out[1] = y; return true; } };
    const solid = Object.assign(Object.create(window.Graph3d.Solid.prototype), {
      at, kind: "brain", look3d: { bend: -0.5 }, lively: { at: 1000, id: 1, own: [{ source: a, target: b }] },
    });
    const early = solid.signals(ctx, eye, 990);
    const over = solid.signals(ctx, eye, 9000);
    console.log(JSON.stringify([early, drawn, over]));
    """
    out = subprocess.run([NODE, "-e", "\n".join([stub, *files, body])], capture_output=True, text=True)
    assert out.returncode == 0, out.stderr[-400:]
    assert json.loads(out.stdout) == [True, 1, False]


@needs_node
@pytest.mark.parametrize("kind", SCENES)
def test_a_notebook_of_one_big_category_and_a_few_strays_still_stands(kind):
    """The City drew nothing at 60 notes and 1: the single note's plot was narrower than its street."""
    out = _run(f"""
    const out = [];
    for (const [big, few] of [[60, 1], [160, 3], [2000, 1], [1, 1], [0, 300]]) {{
      const list = told(big + few).map((n, i) => ({{ ...n, category: i < big ? "Work" : `Stray ${{i}}` }}));
      const scene = make("{kind}", list);
      const fine = (run) => !run || run.every((v) => Number.isFinite(v));
      out.push([fine(scene.at), fine(scene.faces?.pos), fine(scene.points?.pos), scene.half === undefined || scene.half > 0.001]);
    }}
    console.log(JSON.stringify(out));
    """)
    assert out == [[True] * 4] * 5


@needs_node
def test_every_wall_and_window_of_the_city_says_whose_it_is():
    """The time slider takes a building away with its note, by `whose`; the ground is no note's."""
    out = _run("""
    const scene = make("city", told(12));
    const walls = new Set([...scene.faces.whose].filter((i) => i >= 0));
    const ground = [...scene.faces.whose].filter((i) => i < 0).length;
    console.log(JSON.stringify([walls.size, ground > 0, scene.faces.whose.length === scene.faces.light.length,
      [...scene.points.whose].every((i) => i >= 0)]));
    """)
    assert out == [12, True, True, True]


@needs_node
@pytest.mark.parametrize("many, span", [(1, 0), (30, 40), (400, 0), (2000, 40)])
def test_notes_that_share_one_date_are_a_stair_with_a_step_each(many, span):
    """Notes brought in together stood in one row on one step of an empty arc: there is no calendar in one moment, so each
    note is a step of its own in the order written, and the real time stands at the first and the last."""
    out = _run(f"""
const at = +new Date(2026, 4, 9, 14, 2);
const list = Array.from({{ length: {many} }}, (_, i) => ({{
  id: String(i), category: "", links: 0, at: at + i * {span}, at2: at, words: 1,
}}));
const scene = make("spiral", list);
const own = new Set([...scene.faces.whose]);
const rises = list.every((_, i) => !i || y(scene, i) > y(scene, i - 1) || {span} === 0);
console.log(JSON.stringify([scene.stair, own.size, rises, scene.signs[0].text.startsWith("First, "), scene.signs.length < 10]));""")
    assert out == ["order", many, True, True, True]


@needs_node
def test_a_morning_of_notes_has_an_hour_to_each_turn():
    out = _run("""
const at = +new Date(2026, 4, 9, 8, 0);
const list = Array.from({ length: 24 }, (_, i) => ({
  id: String(i), category: "", links: 0, at: at + i * 7 * 60000, at2: at, words: 1,
}));
const scene = make("spiral", list);
console.log(JSON.stringify([scene.stair, scene.signs.some((s) => s.text === "Quarter past")]));""")
    assert out == ["hour", True]


@needs_node
@pytest.mark.parametrize("kind", ["islands", "city"])
def test_every_closed_face_looks_outward_so_only_its_front_is_painted(kind):
    """The painters leave out the back of a `closed` scene's faces (the Canvas 2D frame at 500 notes: 45 ms, then 21): a face
    wound the wrong way would be a hole in a wall."""
    out = _run(f"""
const scene = make("{kind}", told(60)); const {{ pos, whose, closed }} = scene.faces;
let wrong = 0;
for (let i = 0; i < pos.length; i += 9) {{
  const p = [0, 3, 6].map((k) => [pos[i + k], pos[i + k + 1], pos[i + k + 2]]);
  const [u, v] = [p[1].map((n, k) => n - p[0][k]), p[2].map((n, k) => n - p[0][k])];
  const n = [u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]];
  const own = whose[i / 9];
  const mid = own < 0 ? null : [scene.foot[own * 3], 0, scene.foot[own * 3 + 2]];
  const out = mid ? [p[0][0] + p[2][0] - 2 * mid[0], 0, p[0][2] + p[2][2] - 2 * mid[2]] : [0, 0, 0];
  const wall = Math.abs(n[1]) < 1e-9;
  if (wall ? n[0] * out[0] + n[2] * out[2] <= 0 : n[1] < 0) wrong += 1;
}}
console.log(JSON.stringify([closed, wrong, scene.faces.shade.length === whose.length * 3]));""")
    assert out == [True, 0, True]


@needs_node
def test_the_plain_painter_paints_a_closed_scene_front_only_and_a_square_once():
    paint = (JS / "graph-3d-paint.js").read_text(encoding="utf-8")
    out = _run(paint + """
let filled = 0;
const ctx = new Proxy({}, { get: (_, k) => (k === "fill" ? () => { filled += 1; } : () => {}), set: () => true });
globalThis.document = { createElement: () => ({ getContext: () => ctx, width: 1, height: 1 }) };
const one = make("city", [{ id: "1", category: "", links: 0, at: NOW, words: 500, at2: NOW }]);
const own = [...one.faces.whose].map((w, i) => (w === 0 ? i : -1)).filter((i) => i >= 0);
const pos = Float32Array.from(own.flatMap((i) => [...one.faces.pos.subarray(i * 9, i * 9 + 9)]));
const painter = S.painter({ plain: true, deep: true });
const eye = S.lens({ yaw: 0.6, pitch: 0.6, dist: 3, x: 0, y: 0, z: 0 }, { w: 800, h: 600, cx: 400, cy: 300 });
const draw = (closed) => {
  painter.load({ points: [], lines: [], faces: { pos, rgb: new Float32Array(pos.length).fill(0.5), closed } });
  filled = 0;
  painter.draw(eye, { dpr: 1, dim: 1, far: 0.4, fog: [0, 0, 0], wide: 1, notes: new Float32Array(0) });
  return filled;
};
console.log(JSON.stringify([own.length, draw(false), draw(true)]));""")
    assert out == [10, 5, 3], "five sides of a building, of which two walls and the roof face the eye"


@needs_node
def test_the_plain_painter_lays_the_sea_first_and_draws_lines_of_one_colour_at_once():
    """By its middle alone a wedge of sea was painted over half an island; and 3,000 pieces of link were 3,000 strokes."""
    paint = (JS / "graph-3d-paint.js").read_text(encoding="utf-8")
    out = _run(paint + """
const inks = []; let strokes = 0;
const ctx = new Proxy({}, {
  get: (_, k) => (k === "stroke" ? () => { strokes += 1; } : () => {}),
  set: (_, k, v) => { if (k === "fillStyle") inks.push(v); return true; },
});
globalThis.document = { createElement: () => ({ getContext: () => ctx, width: 1, height: 1 }) };
const painter = S.painter({ plain: true, deep: true });
const eye = S.lens({ yaw: 0, pitch: 0.8, dist: 3, x: 0, y: 0, z: 0 }, { w: 800, h: 600, cx: 400, cy: 300 });
const land = [-0.2, 0.05, -0.2, -0.2, 0.05, 0.2, 0.2, 0.05, 0.2], sea = [-0.1, -0.01, 0.4, 0, -0.01, 1.2, 0.1, -0.01, 0.4];
const lines = Array.from({ length: 300 }, (_, i) => ({ from: [i / 900, 0, 0], to: [0, 0.2, 0], inks: [[1, 0, 0, 0.5]] }));
painter.load({ points: [], lines, faces: { pos: Float32Array.from([...land, ...sea]), rgb: Float32Array.from([...Array(9).fill(1), ...Array(9).fill(0)]) } });
painter.draw(eye, { dpr: 1, dim: 1, far: 0, fog: [0, 0, 0], wide: 1, notes: new Float32Array(0) });
console.log(JSON.stringify([inks, strokes]));""")
    assert out == [["rgb(0 0 0)", "rgb(255 255 255)"], 1]


KEY_PAGE = """
globalThis.window = globalThis;
class El {
  constructor(tag) { Object.assign(this, { tag, children: [], dataset: {}, attrs: {}, on: {}, textContent: "", names: new Set() }); }
  set className(v) { this.names = new Set(v.split(" ").filter(Boolean)); }
  get className() { return [...this.names].join(" "); }
  get classList() { const n = this.names; return { add: (...c) => c.forEach((x) => n.add(x)), contains: (c) => n.has(c),
    toggle: (c, on = !n.has(c)) => (on ? n.add(c) : n.delete(c)) }; }
  append(...all) { this.children.push(...all); }
  replaceChildren(...all) { this.children = all; }
  setAttribute(k, v) { this.attrs[k] = v; }
  addEventListener(k, f) { this.on[k] = f; }
  dispatchEvent() { this.on.change?.(); }
  remove() { this.gone = true; }
  focus() {}
  get firstChild() { return this.children[0]; }
  get words() { return this.gone ? "" : this.textContent + this.children.map((c) => c.words ?? c).join(""); }
  querySelectorAll() { return []; }
  querySelector(q) { const all = (e) => e.children.flatMap((c) => (c.children ? [c, ...all(c)] : []));
    return all(this).find((c) => c.names.has(q.slice(1))) || null; }
  getBoundingClientRect() { return { left: 0, top: 0, right: this.broad ? 380 : 200, bottom: 90, width: this.broad ? 380 : 200 }; }
}
const els = Object.fromEntries(["graph-scene-key", "graph-layout", "graph-legend-toggle", "graph-box", "lock-overlay"].map((id) => [id, new El("div")]));
els["lock-overlay"].className = "hidden";
els["graph-layout"].options = ["force:Web", "city:City", "galaxy:Galaxy", "ocean:Ocean", "islands:Islands", "brain:Brain", "spiral:Spiral"].map((o) => ({ value: o.split(":")[0], textContent: o.split(":")[1] }));
const legend = new El("div");
globalThis.document = { createElement: (t) => new El(t), getElementById: (id) => els[id], querySelector: () => legend, addEventListener() {} };
globalThis.matchMedia = () => ({ matches: false });
const kept = {};
globalThis.prefs = { get: (k, d) => kept[k] ?? d, set: (k, v) => { kept[k] = v; } };
globalThis.nounCount = (n, word) => `${n} ${word}${n === 1 ? "" : "s"}`;
globalThis.enhanceSelect = { groups: { scenes: { before: () => "force" } } };
globalThis.graphHighlightIds = null;
globalThis.applyGraphHighlight = () => {};
const nodes = Array.from({ length: 4 }, (_, i) => ({ id: i, preview: `Note ${i}` }));
globalThis.GraphCanvasKit = { gcTab: { nodes, canvas: { getBoundingClientRect: () => ({ left: 0, top: 0, width: 390 }) }, userZoomed: true },
  gcIsNote: () => true, gcVisibleAtTime: () => true };
globalThis.Graph3d = { said: new Proxy({}, { get: (_, kind) => () => `what ${String(kind)} says.` }), tour: { start() {} } };
const told = nodes.map((_, i) => ({ category: i ? "Work" : "Home", links: i === 2 ? 0 : i + 1, words: i * 100, at: 1.7e12 + i * 1e9, at2: 1.7e12 + i * 1e9 }));
const looked = [];
const solid = (kind, more) => ({ kind, told, look: (n) => looked.push(n.id), frame: (_, some) => looked.push(some?.length ?? "all"), ...more });
const key = els["graph-scene-key"];
"""


def _key(body: str):
    script = KEY_PAGE + (JS / "graph-3d-key.js").read_text(encoding="utf-8") + body
    run = subprocess.run([NODE, "-e", script], capture_output=True, text=True)
    assert run.returncode == 0, run.stderr[-600:]
    return json.loads(run.stdout)


@needs_node
def test_a_scenes_key_says_what_it_shows_and_one_true_thing_of_these_notes():
    out = _key("""
const S = window.Graph3d;
const said = ["galaxy", "brain", "islands", "city", "ocean"].map((kind) => { S.key.settle(solid(kind, { by: "links" })); return key.words; });
const go = () => key.querySelector(".graph-scene-key-acts").children[0].on.click();
S.key.settle(solid("city")); go();
S.key.settle(solid("brain")); go(); const lit = [...graphHighlightIds];
go(); const twice = graphHighlightIds;
go(); S.key.settle(solid("city")); const next = graphHighlightIds;
S.key.settle(solid("brain")); go(); const other = (graphHighlightIds = new Set([9]));
S.key.leave();
console.log(JSON.stringify({ said, looked, lit, out: [twice, next, graphHighlightIds === other], left: [key.words, key.classList.contains("hidden")] }));""")
    galaxy, brain, islands, city, ocean = out["said"]
    assert "Best linked: Note 3, 4 links" in galaxy and "What galaxy says." in galaxy
    assert "Biggest part: Work, 3 notes" in brain
    assert "On the water: 1 unlinked note" in islands
    assert "Tallest: Note 3, 300 words" in city and "Back to" in city and "Web" in city
    assert "Deepest: Note 0, changed" in ocean
    assert out["looked"][:2] == [3, 3] and out["lit"] == [1, 2, 3]
    assert out["out"] == [None, None, True], "a second press or the next scene puts it out, and nobody else's"
    assert out["left"] == ["", True]


@needs_node
def test_the_key_goes_with_the_legend_and_folds_out_of_the_way_of_a_hand_on_a_phone():
    out = _key("""
const S = window.Graph3d;
const at = () => [key.classList.contains("hidden"), key.classList.contains("folded"), key.words.includes("Drag to turn")];
S.key.settle(solid("city")); const wide = [at()];
S.key.turned(); wide.push(at());
key.broad = true; const under = S.key.under(); S.key.turned(); wide.push(at());
S.key.settle(solid("ocean")); wide.push(at());
key.children.at(-2).on.click(); S.key.settle(solid("city")); wide.push(at());
legend.className = "legend-collapsed"; S.key.settle(solid("city")); wide.push(at());
console.log(JSON.stringify([under, wide]));""")
    under, steps = out
    assert under == 90
    assert steps == [
        [False, False, True],
        [False, False, False],  # a wide map: only the line on how to turn goes
        [False, True, False],
        [False, False, False],  # the next scene says what it shows
        [False, True, False],  # folded by hand, it stays folded
        [True, True, False],
    ]


@needs_node
def test_the_screensavers_galaxy_does_not_burn_out_with_many_notes_or_on_a_phone():
    """Every note glowed as large with 420 of them on a phone as with 40 on a desk: they added up to one white patch."""
    saver = (JS / "screensaver-galaxy.js").read_text(encoding="utf-8")
    out = _run("""
const clamp = (v, a = 0, b = 1) => Math.min(b, Math.max(a, v));
globalThis.screensaverPaint = {
  css: String, clamp, ease: (a, b, v) => a + (b - a) * v, mix: (a, b, t) => a.map((n, i) => n + (b[i] - n) * t),
  life: { list: (n, f) => Array.from({ length: n }, (_, i) => f(i)), stars: () => () => {}, meteors: () => () => {} },
};
globalThis.screensaverPlaces = {};
const kept = {};
globalThis.prefs = { json: () => kept };
""" + saver + """
function light(many, w) {
  Object.assign(kept, { hues: [20, 200], stars: Array.from({ length: many }, (_, i) => [i % 2, 100, i ? [Math.floor(i / 3)] : []]) });
  const roll = S.dice(4);
  Object.assign(roll, { pick: (list) => list[0], of: (a, b) => a + (b - a) * roll() });
  const place = screensaverPlaces.galaxy({ roll, run: { quiet: true } });
  let sum = 0;
  const sprite = (sheet, cell, x, y, wide, high, turn, ink, lit) => { if (cell === "glow" && wide < 200) sum += wide * high * lit; };
  place.frame({ pace: { gap: 0 }, back: { low() {}, sprite }, sheet: 0, cells: { glow: "glow", disc: "disc" }, size: [w] }, 0);
  return sum / Math.min(w, 1000) ** 2;
}
console.log(JSON.stringify([light(40, 1600), light(420, 1600), light(420, 460)]));""")
    few, many, phone = out
    assert few > 0.01
    assert many < few * 4 and phone < few * 6, out


@needs_node
def test_the_key_finds_again_when_the_time_slider_moves():
    out = _key("""
const S = window.Graph3d;
let seen = () => true;
globalThis.GraphCanvasKit.gcVisibleAtTime = (node) => seen(node);
globalThis.setTimeout = (work) => { work(); return 1; };
S.key.settle(solid("city")); const all = key.words.includes("Note 3, 300 words");
seen = (node) => node.id < 2; S.key.changed();
console.log(JSON.stringify([all, key.words.includes("Note 1, 100 words")]));""")
    assert out == [True, True]
    assert "S.key.changed()" in (JS / "graph-3d.js").read_text(encoding="utf-8")


def test_a_flight_to_a_note_puts_it_in_the_middle_from_the_whole_scene_too():
    """Judged by where the view stood, not where it was going: the Ocean's deepest note ended under the legend."""
    look = (JS / "graph-3d.js").read_text(encoding="utf-8")
    look = look[look.index("    look(node, always = false) {") :][:1100]
    assert "const near = dist < this.cam.fit" in look and look.index("const dist = always") < look.index("const near")
