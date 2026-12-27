"""Source text: the last tests read where the views are chosen, loaded and let go, since the drawing itself (WebGL, names,
the pointer) is measured in a browser and cannot run here.

The 3D views of the notes (L-graph-2803), Galaxy and Brain: where everything stands, run in node.
"""

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest
from tests._app_js import index_html_text

ROOT = Path(__file__).resolve().parent.parent
JS = ROOT / "frontend" / "js"
NODE = shutil.which("node")
needs_node = pytest.mark.skipif(NODE is None, reason="node is not installed")

NOTES = """
const S = window.Graph3d;
const DAY = 86400000;
function notes(n, cats = 7) {
  return Array.from({ length: n }, (_, i) => ({
    id: String(i + 1), category: "C" + (i * i) % cats, links: Math.round(40 / (1 + ((i * 7) % n) / 3)), at: 1.7e12 - ((i * 13) % n) * DAY,
  }));
}
const spot = (at, i) => [at[i * 3], at[i * 3 + 1], at[i * 3 + 2]];
const VIEW = { w: 1200, h: 760, cx: 600, cy: 380 };
const ROOM = { left: 60, top: 70, right: 1140, bottom: 700 };
"""


def _run(body: str):
    script = "\n".join(["globalThis.window = globalThis;", (JS / "graph-3d-shape.js").read_text(encoding="utf-8"), NOTES, body])
    return json.loads(subprocess.run([NODE, "-e", script], capture_output=True, text=True, check=True).stdout)


@needs_node
def test_the_best_linked_notes_stand_nearest_the_centre():
    out = _run("""
    const list = notes(500);
    const { at, rings } = S.galaxy(list);
    const far = list.map((n, i) => Math.hypot(at[i * 3], at[i * 3 + 2]));
    const by = list.map((n, i) => i).sort((a, b) => far[a] - far[b]);
    const mean = (ids) => ids.reduce((s, i) => s + list[i].links, 0) / ids.length;
    console.log(JSON.stringify({ inner: mean(by.slice(0, 50)), outer: mean(by.slice(-50)), rings: rings.map((r) => [r.r, r.first.links, r.last.links]),
      count: rings.reduce((s, r) => s + r.count, 0) }));
    """)
    assert out["inner"] > 5 * out["outer"]
    assert out["count"] == 500
    radii = [ring[0] for ring in out["rings"]]
    assert radii == sorted(radii)
    #: No orbit holds a note better linked than one on the orbit inside it.
    for inner, outer in zip(out["rings"], out["rings"][1:], strict=False):
        assert inner[2] >= outer[1]


@needs_node
def test_by_age_the_newest_notes_stand_nearest_the_centre():
    out = _run("""
    const { rings } = S.galaxy(notes(300), "age");
    console.log(JSON.stringify(rings.map((r) => [r.first.at, r.last.at])));
    """)
    for inner, outer in zip(out, out[1:], strict=False):
        assert inner[1] >= outer[0]


@needs_node
@pytest.mark.parametrize("kind", ["galaxy", "brain"])
@pytest.mark.parametrize("many", [1, 2, 3, 40, 500])
def test_every_note_has_a_place_of_its_own(kind, many):
    out = _run(f"""
    const list = notes({many});
    const a = S.{kind}(list).at, b = S.{kind}(list).at;
    let near = 9;
    for (let i = 0; i < list.length; i += 1) for (let j = 0; j < i; j += 1) near = Math.min(near, Math.hypot(...spot(a, i).map((v, k) => v - spot(a, j)[k])));
    console.log(JSON.stringify({{ sound: a.every(Number.isFinite), same: a.every((v, i) => v === b[i]), near, far: Math.max(...a.map(Math.abs)) }}));
    """)
    assert out["sound"] and out["same"], "a scene built again stands where it stood"
    assert out["near"] > 0.02
    assert out["far"] < 1.4


@needs_node
def test_an_empty_notebook_has_a_scene_with_nothing_in_it():
    assert _run("console.log(JSON.stringify([S.galaxy([]).at.length, S.brain([]).at.length, S.dust(S.galaxy([]).at, [], 50).pos.every(Number.isFinite)]))") == [0, 0, True]


@needs_node
def test_a_category_has_one_part_of_the_brain():
    """A note's nearest neighbours are mostly of its own category: about one in seven would be, were they mixed."""
    out = _run("""
    const list = notes(500);
    const { at } = S.brain(list);
    let own = 0;
    list.forEach((n, i) => {
      const gap = (j) => Math.hypot(...spot(at, i).map((v, k) => v - spot(at, j)[k]));
      const near = list.map((_, j) => j).filter((j) => j !== i).sort((a, b) => gap(a) - gap(b)).slice(0, 5);
      own += near.filter((j) => list[j].category === n.category).length / 5;
    });
    console.log(JSON.stringify(own / list.length));
    """)
    assert out > 0.7


@needs_node
def test_the_brain_is_two_halves_with_folds():
    out = _run("""
    const { pos, shade } = S.brainCloud(7000);
    let [left, right, seam] = [0, 0, 0];
    for (let i = 0; i < pos.length; i += 3) { if (pos[i] < -0.01) left += 1; else if (pos[i] > 0.01) right += 1; else if (pos[i + 1] > 0.3) seam += 1; }
    console.log(JSON.stringify({ n: shade.length, left, right, seam, dark: shade.filter((s) => s < 0.35).length }));
    """)
    assert out["n"] > 4000
    assert abs(out["left"] - out["right"]) < 0.03 * out["n"]
    assert out["seam"] == 0, "the long groove between the halves is open on top"
    assert out["dark"] > 0.05 * out["n"]


@needs_node
@pytest.mark.parametrize("kind", ["galaxy", "brain"])
def test_the_whole_scene_fits_the_room_at_any_angle(kind):
    out = _run(f"""
    const at = S.{kind}(notes(500)).at;
    const out = [0, 0, 0], worst = [];
    for (let i = 0; i < 24; i += 1) {{
      const cam = {{ ...S.camera("{kind}"), yaw: i * 0.7, pitch: Math.sin(i) * 1.3 }};
      const got = S.fit(cam, VIEW, at, ROOM);
      const eye = S.lens({{ ...cam, dist: got.dist }}, {{ ...VIEW, cx: got.cx, cy: got.cy }});
      let over = -99;
      for (let k = 0; k < at.length; k += 3) {{
        if (!eye.see(at[k], at[k + 1], at[k + 2], out)) over = 999;
        over = Math.max(over, ROOM.left - out[0], out[0] - ROOM.right, ROOM.top - out[1], out[1] - ROOM.bottom);
      }}
      worst.push(over);
    }}
    console.log(JSON.stringify(worst));
    """)
    assert max(out) <= 0.01
    assert min(out) > -60, "and no smaller than it need be"


@needs_node
def test_the_shader_and_the_page_see_a_point_in_the_same_place():
    out = _run("""
    const eye = S.lens({ yaw: 0.8, pitch: -0.4, dist: 2.4, x: 0.1, y: -0.2, z: 0.05 }, VIEW);
    const p = [0.3, 0.5, -0.7], got = [0, 0, 0];
    eye.see(...p, got);
    const [x, y, z] = [p[0] - 0.1, p[1] + 0.2, p[2] - 0.05], t = eye.turn;
    const v = [0, 3, 6].map((r) => t[r] * x + t[r + 1] * y + t[r + 2] * z), depth = 2.4 - v[2];
    console.log(JSON.stringify([got, [VIEW.cx + v[0] * eye.focal / depth, VIEW.cy - v[1] * eye.focal / depth, depth]]));
    """)
    assert out[0] == pytest.approx(out[1])


@needs_node
def test_turning_to_a_note_brings_it_to_the_front_the_short_way():
    out = _run("""
    const at = S.brain(notes(60)).at, out = [0, 0, 0], bad = [];
    for (let i = 0; i < 60; i += 1) {
      const p = spot(at, i), turn = S.facing(...p);
      S.lens({ ...S.camera("brain"), ...turn }, VIEW).see(...p, out);
      if (out[2] > 3) bad.push(i);
    }
    const turns = [[0.1, 6.2], [6.2, 0.1], [0, 3], [-20, 1]].map(([a, b]) => Math.abs(S.nearTurn(a, b) - a));
    console.log(JSON.stringify({ bad, turns }));
    """)
    assert out["bad"] == []
    assert max(out["turns"]) <= 3.1416


@needs_node
@pytest.mark.parametrize("many", [40, 500, 2000])
@pytest.mark.parametrize("wide,high", [(1200, 760), (360, 560)])
def test_no_name_covers_another(many, wide, high):
    out = _run(f"""
    const view = {{ w: {wide}, h: {high}, cx: {wide} / 2, cy: {high} / 2 }};
    const list = notes({many}), {{ at }} = S.galaxy(list), eye = S.lens(S.camera("galaxy"), view), p = [0, 0, 0];
    const names = list.map((n, i) => {{ eye.see(...spot(at, i), p); return {{ x: p[0], y: p[1], r: 6, w: 60 + (i * 37) % 120, must: i === 0 }}; }});
    const seats = S.seat(names, view, S.nameRoom(view));
    let over = 0, out = 0;
    seats.forEach((a, i) => {{
      if (a.x < 0 || a.y < 0 || a.x + a.w > view.w || a.y + a.h > view.h) out += 1;
      for (const b of seats.slice(0, i)) if (a.x < b.x + b.w && b.x < a.x + a.w && a.y < b.y + b.h && b.y < a.y + a.h) over += 1;
    }});
    console.log(JSON.stringify({{ n: seats.length, over, out, first: seats[0]?.of === names[0], room: S.nameRoom(view) }}));
    """)
    assert out["over"] == out["out"] == 0
    assert 4 <= out["n"] <= out["room"]
    assert out["first"], "the note pointed at always has its name"


@needs_node
def test_a_dot_marked_to_hold_keeps_its_place_clear_of_names():
    out = _run("""
    const names = [{ x: 600, y: 380, r: 6, w: 90 }, { x: 640, y: 380, r: 9, w: 90, hold: true }];
    const seats = S.seat(names, VIEW, 5);
    const dot = { x: 631, y: 371, w: 18, h: 18 };
    const over = (b) => b.x < dot.x + dot.w && dot.x < b.x + b.w && b.y < dot.y + dot.h && dot.y < b.y + b.h;
    console.log(JSON.stringify({ n: seats.length, first: seats.filter((b) => b.of === names[0]).map(over) }));
    """)
    assert out["n"] == 2
    assert out["first"] == [False]


@needs_node
def test_the_name_of_a_part_of_a_scene_looks_further_for_room_than_a_notes_name():
    """Three of seven islands stood without a name: each of the four places beside its middle was taken."""
    out = _run("""
    const round = [[600, 380], [500, 380], [700, 380], [600, 360], [600, 400]].map(([x, y]) => ({ x, y, r: 12, w: 90, hold: true }));
    const wall = [{ left: 480, top: 345, right: 720, bottom: 415 }];
    const got = [true, false].map((part) => S.seat([{ x: 600, y: 380, r: 0, w: 60, part }, ...round], VIEW, 12, 18, wall).filter((b) => b.of.part).length);
    const seat = S.seat([{ x: 600, y: 380, r: 0, w: 60, part: true }], VIEW, 1, 18, wall)[0];
    console.log(JSON.stringify([...got, Math.abs(seat.y + 9 - 380), S.seat([{ x: 600, y: 380, r: 0, w: 60 }], VIEW, 1, 18, wall).length]));
    """)
    assert out[0] == 1 and out[3] == 0
    assert out[2] < 90, "still beside what it names"


def test_a_fit_by_hand_brings_back_the_height_a_scene_is_seen_from():
    """A scene dragged to its edge is a line, and Fit to screen kept it one. A resize or a finding leaves the tilt alone."""
    whole = _source("graph-render.js").split("function graphFitWhole() {")[1].split("\n  }\n")[0]
    assert whole.index("solid?.upright()") < whole.index("fitGraphToView(")
    solid = _source("graph-3d.js")
    #: `angle` is where the camera lands, the turn with the tilt: fitted in passing, the Galaxy ran into the legend.
    assert "const angle = { yaw: turned ?? this.cam.yaw, pitch };" in solid
    assert solid.count("upright(") == 1 and "S.fit({ ...this.cam, ...angle }" in solid


def _source(name: str) -> str:
    return (JS / name).read_text(encoding="utf-8")


def test_the_views_are_chosen_beside_the_others_and_load_only_then():
    page = index_html_text()
    select = page[page.index('id="graph-layout"') :]
    select = select[: select.index("</select>")]
    for kind in ("galaxy", "brain", "subway"):
        assert f'value="{kind}"' in select
    lazy = _source("lazy-entries.js")
    bundle = re.search(r"^  graph3d: \[(.*?)\]", lazy, re.M).group(1)
    files = re.findall(r"/js/(graph-3d[\w-]*\.js)", bundle)
    assert files == ["graph-3d-shape.js", "graph-3d-places.js", "graph-3d-paint.js", "graph-3d.js", "graph-3d-key.js", "graph-3d-tour.js"]
    #: No other bundle and no script tag fetches them, so a person who never opens one never pays for it.
    assert lazy.count("graph-3d") == len(files)
    assert "graph-3d" not in page
    assert 'if (graphLayout.scenes.includes(graphLayout())) await ensureModule("graph3d");' in _source("graph-render.js")


def test_the_graphics_memory_goes_with_the_layout_and_the_tab():
    frame = _source("graph-canvas-frame.js")
    assert "else if (!solid) s.solid?.leave();" in frame
    stop = _source("graph-canvas-worker.js")
    stop = stop[stop.index("function gcStop(") :]
    assert "s.solid?.leave()" in stop[: stop.index("\n  }\n")]
    assert "loseContext" in _source("graph-3d-paint.js")


def test_orbits_keep_the_choice_and_reset_with_the_rest():
    page = index_html_text()
    assert 'id="graph-orbits"' in page
    assert '"graph-orbits": "links"' in _source("graph.js")


def test_the_screensaver_stands_on_the_same_shapes_and_shows_no_word():
    from tessellate.ai.screensaver_asks import SCENES

    scene = SCENES["galaxy"]
    assert scene["files"] == ["galaxy"] and "from" not in scene
    control = _source("screensaver-control.js")
    assert 'LAZY_MODULES["screensaver-galaxy"] ??= ["/js/graph-3d-shape.js", "/js/screensaver-galaxy.js"]' in control
    #: The numbers it reads are kept while it is the one chosen, as for the constellation.
    assert 'const OF_NOTES = ["sky", "galaxy"];' in control
    own = _source("screensaver-galaxy.js")
    assert 'prefs.json("screensaver-sky"' in own
    assert not re.search(r"fillText|textContent|innerHTML|allEntries|\bapi\(", own)


def test_a_lock_empties_what_the_map_says_and_ends_the_tour():
    """The list for a screen reader and the tour's note name are the notebook's words; the tour's clock went on under the
    lock and said the next note's name."""
    tour = _source("graph-3d-tour.js")
    assert "words.dataset.holdsNotebook" in tour and "bar.name.firstChild.dataset.holdsNotebook" in tour
    lock = tour[tour.index('addEventListener("lockscreen"') :]
    assert '"hidden")) stop();' in lock and "else if (solid) list();" in lock
