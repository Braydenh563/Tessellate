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
    known = re.search(r"const GRAPH_SCENES = (\[.*?\]);", (JS / "graph-layout.js").read_text(encoding="utf-8")).group(1)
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
