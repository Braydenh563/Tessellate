"""The calm map (MINDMAP_PLAN decision 49, L-mindmap-6600).

"there are still a lot of issues with the map is ui/ux with visuals,
accessibility and look and everything. it is just messy" (2026-12-26). Measured
before: 31 of 31 topics outlined and shadowed at one width, 7 text sizes, 11
line colours, 12 fold buttons at rest, 113 tab stops on a 30-topic map.

A map nobody gave a look draws calm: the centre filled, the main branches
tinted, everything deeper plain words on a thin line. A map whose maker chose a
look keeps it, Classic included.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess

import pytest

from tessellate.api.routes_whiteboard import MAP_BRANCH_PALETTES
from tessellate.core.board_model import MAP_THEME_FIELDS, map_look_names
from tests._app_js import FRONTEND_DIR

THEME_JS = (FRONTEND_DIR / "js/whiteboard-map-theme.js").read_text(encoding="utf-8")

THEMES = [
    {}, {"font_size": 19}, {"legend": True}, {"hierarchy": "calm"}, {"hierarchy": "calm", "font": "serif"},
    {"hierarchy": "classic"}, {"hierarchy": "boxed"}, {"hierarchy": "boxed", "palette": "calm"}, {"palette": "deep"},
    {"palette": "classic"}, {"levels": {"0": {"bold": True}}},
]


def _map(client):
    board = client.post("/whiteboard/boards", json={"name": "Calm", "type": "map", "layout": "tree-right"})
    assert board.status_code == 201, board.text
    return board.json()["id"]


def _node(client, board_id, text, parent_id=None):
    made = client.post(f"/whiteboard/boards/{board_id}/nodes", json={"kind": "topic", "parent_id": parent_id, "text": text})
    assert made.status_code == 201, made.text
    return made.json()


def _preview(client, board_id):
    row = next(b for b in client.get("/whiteboard/boards").json() if b["id"] == board_id)
    return {i["label"]: i for i in row["preview_items"]}


def _node_js(script):
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    out = subprocess.run([node, "-e", script], capture_output=True, text=True, timeout=30, check=False)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


def _theme_names():
    """`wbMapLevelLooks.names` and `.patch` as the canvas file writes them, on a stand-in function."""
    start = THEME_JS.index("wbMapLevelLooks.names = ")
    return "const wbMapLevelLooks = () => ({});\n" + THEME_JS[start : THEME_JS.index("\n};", THEME_JS.index("wbMapLevelLooks.patch = ")) + 4]


def _luminance(colour):
    rgb = [int(colour[i : i + 2], 16) / 255 for i in (1, 3, 5)]
    lin = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb]
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]


def test_a_map_nobody_themed_is_calm_and_an_older_look_keeps_classic():
    assert map_look_names({}) == ("calm", "calm")
    assert map_look_names({"font_size": 19}) == ("classic", "classic")
    assert map_look_names({"hierarchy": "boxed"}) == ("boxed", "classic")
    assert map_look_names({"hierarchy": "calm", "font": "serif"}) == ("calm", "calm")
    assert map_look_names({"palette": "deep"}) == ("classic", "deep")


def test_the_canvas_reads_a_theme_as_the_server_does():
    """Two readers of one rule: the canvas resolves the hierarchy, the server the colours."""
    got = _node_js(
        f"{_theme_names()}\n"
        f"console.log(JSON.stringify({json.dumps(THEMES)}.map((t) => wbMapLevelLooks.names(t))))"
    )
    assert [(g["hierarchy"], g["palette"]) for g in got] == [map_look_names(t) for t in THEMES]


def test_a_first_change_to_a_calm_map_keeps_it_calm():
    """`{shape: "pill"}` alone would read as an older look and turn the map Classic."""
    cases = [
        [{}, {"shape": "pill"}], [{}, {"hierarchy": "boxed"}], [{}, {"palette": "deep"}],
        [{"font_size": 19}, {"shape": "pill"}], [{"hierarchy": "boxed"}, {"font": "serif"}],
        [{"hierarchy": "calm", "palette": "calm", "shape": "pill"}, {"shape": None}],
    ]
    got = _node_js(
        f"{_theme_names()}\n"
        f"console.log(JSON.stringify({json.dumps(cases)}.map(([t, p]) => wbMapLevelLooks.patch(t, p))))"
    )
    assert got[0] == {"shape": "pill", "hierarchy": "calm", "palette": "calm"}
    assert got[1] == {"hierarchy": "boxed", "palette": "calm"}
    assert got[2] == {"hierarchy": "calm", "palette": "deep"}
    #: An older look keeps what it draws, said by name from now on.
    assert got[3] == {"shape": "pill", "hierarchy": "classic", "palette": "classic"}
    assert got[4] == {"font": "serif", "palette": "classic"}
    assert got[5] == {"shape": None}


def test_a_reset_leaves_a_map_with_no_look_calm():
    """Every key nulled is a map given no look, so no name is written back."""
    got = _node_js(
        f"{_theme_names()}\n"
        'console.log(JSON.stringify(wbMapLevelLooks.patch({hierarchy: "boxed", font: "serif"}, {hierarchy: null, font: null})))'
    )
    assert got == {"hierarchy": None, "font": None}


def test_calm_and_classic_are_both_choices(client):
    assert {"calm", "classic"} <= MAP_THEME_FIELDS["hierarchy"]
    assert {"calm", "classic"} <= MAP_THEME_FIELDS["palette"]
    for key in ("hierarchy", "palette"):
        block = THEME_JS[THEME_JS.index(f'key: "{key}"'):]
        offered = set(re.findall(r'\["([a-z]*)", "', block[: block.index("] },")]))
        assert offered == set(MAP_THEME_FIELDS[key]), key
    board = _map(client)
    client.put(f"/whiteboard/boards/{board}", json={"theme": {"hierarchy": "classic", "palette": "classic"}})
    tree = client.get(f"/whiteboard/boards/{board}/tree").json()
    assert tree["theme"] == {"hierarchy": "classic", "palette": "classic"}
    assert tree["palette"] == MAP_BRANCH_PALETTES["classic"]


def test_every_calm_colour_reads_on_both_papers_with_white_on_it():
    """A line needs 3:1 (WCAG 1.4.11) and a filled topic's words 4.5:1; the
    dark paper is `--modal-bg` in the dark theme."""
    dark = _luminance("#181b25")
    for colour in MAP_BRANCH_PALETTES["calm"]:
        own = _luminance(colour)
        assert 1.05 / (own + 0.05) >= 4.5, colour
        assert (own + 0.05) / (dark + 0.05) >= 3, colour


def test_the_thumbnail_draws_the_calm_look(client):
    board = _map(client)
    root = _node(client, board, "Trip")
    main = _node(client, board, "Where to stay", root["id"])
    _node(client, board, "Inn", main["id"])
    calm = _preview(client, board)
    assert (calm["Trip"]["shape"], calm["Where to stay"]["shape"], calm["Inn"]["shape"]) == ("solid", "tint", "plain")
    assert calm["Where to stay"]["color"] == MAP_BRANCH_PALETTES["calm"][0]
    #: As wide as its words, so three letters are not the box of thirteen.
    assert calm["Inn"]["w"] < calm["Where to stay"]["w"] / 2
    client.put(f"/whiteboard/boards/{board}", json={"theme": {"hierarchy": "classic", "palette": "classic"}})
    classic = _preview(client, board)
    assert "shape" not in classic["Inn"]
    assert classic["Inn"]["w"] == classic["Where to stay"]["w"]
    assert classic["Where to stay"]["color"] == MAP_BRANCH_PALETTES["classic"][0]


def test_a_calm_thumbnails_lines_stop_at_the_topics_sides(client):
    """Tints and bare words cover nothing, so a centre-to-centre line would show through the words."""
    board = client.post("/whiteboard/boards", json={"name": "Sides", "type": "map", "layout": "tree-right"}).json()
    url = f"/whiteboard/boards/{board['id']}/nodes"
    root = client.post(url, json={"kind": "topic", "text": "Root", "x": 0, "y": 0}).json()
    client.post(url, json={"kind": "topic", "text": "Child", "parent_id": root["id"], "x": 400, "y": 90})
    row = next(b for b in client.get("/whiteboard/boards").json() if b["id"] == board["id"])
    at = {i["label"]: i for i in row["preview_items"]}
    edge = row["preview_edges"][0]
    assert abs(edge["x1"] - (at["Root"]["x"] + at["Root"]["w"])) < 0.001
    assert abs(edge["x2"] - at["Child"]["x"]) < 0.001


def test_a_link_into_a_folded_branch_ends_at_the_topic_that_holds_it():
    """It hung in the empty place the hidden topic had; both ends inside one fold is no line."""
    js = (FRONTEND_DIR / "js/whiteboard-map-radial.js").read_text(encoding="utf-8")
    start = js.index("wbMapCrossLinkLook.shown = ")
    shown = js[start : js.index("\n};", start) + 3]
    got = _node_js(
        "const nodes = [{id: 1}, {id: 2, parent_id: 1}, {id: 3, parent_id: 2}, {id: 4, parent_id: 3}, {id: 5}];\n"
        "const index = {byId: new Map(nodes.map((n) => [n.id, n]))};\n"
        "const wbMapCrossLinkMemo = {}, wbMapCrossLinkLook = {}, wbMapConcealed = () => new Set([3, 4, 5]);\n"
        f"{shown}\n"
        "console.log(JSON.stringify(nodes.map((n) => wbMapCrossLinkLook.shown(n, index)?.id ?? null)))"
    )
    assert got == [1, 2, 2, 2, None]
    assert "source === target) return wbMapCrossLinkLook.inside" in js


def _file(name):
    return (FRONTEND_DIR / "js" / name).read_text(encoding="utf-8")


def test_a_look_that_draws_boxes_gives_a_hugged_topic_its_box_back_and_lays_out_again():
    """Classic inside the calm look's width broke "People" over two lines, and its boxes ran over each other."""
    js = _file("whiteboard-map-record.js")
    body = js[js.index("async function wbMapSetThemeNow") :]
    body = body[: body.index("\n  }\n")]
    steps = [body.index(s) for s in ("const hugged = wbMapHuggedTopics()", "window.wbMapState =", "wbMapBoxTopics(hugged)")]
    assert steps == sorted(steps)
    assert 'calm !== wbMapLevelLooks.calm()) && wbMapLayout() !== "free") await wbMapTidy(' in body


def test_a_calm_timeline_lists_beside_its_lines_and_a_radial_leaf_keeps_its_words_whole():
    """Its lines ran through the words; a radial leaf was held to 120px and broke a short name over three lines."""
    tidy, edges, link = (_file(f"whiteboard-map-{part}.js") for part in ("tidy", "edges", "link"))
    assert "depth: r.depth + step" in tidy and 'layout === "timeline" && wbMapLevelLooks.calm() ? "elbow"' in tidy
    assert '(layout !== "timeline" || fromRoot || !wbMapLevelLooks.calm())' in edges
    narrow = link[link.index("wbMapNodeSize.narrow = ") :]
    assert narrow.startswith("wbMapNodeSize.narrow = (d) =>\n  !wbMapNodeSize.hugs(d) &&")


def test_the_resize_grip_starts_from_the_height_the_topic_has():
    """A calm topic is one line, 33px, under the grip's 40px floor: the first pixel of a drag made it jump by 7."""
    assert "Math.max(Math.min(WB_MAP_NODE_MIN_H, startH), startH +" in _file("whiteboard-map-notes.js")


def test_a_thumbnail_takes_a_topics_drawn_size_until_its_words_change(client):
    """L-mindmap-6650: marks and a date make a topic wider than its words, so the lines of a fishbone thumbnail
    crossed them (19 of 29 on a 30-topic map). The page sends what it drew; an edit since makes it an estimate again."""
    from tessellate.core import board_thumbs, deps

    board = _map(client)
    root = _node(client, board, "Summer fair")
    marked = _node(client, board, "Budget", root["id"])
    guess = _preview(client, board)["Budget"]["w"]
    sent = client.put(f"/whiteboard/boards/{board}/thumbnail/sizes", json={"sizes": {str(marked["id"]): [310, 30], "999999": [50, 50]}})
    assert sent.status_code == 200, sent.text
    assert sent.json() == {"kept": 1}
    drawn = _preview(client, board)
    assert drawn["Budget"]["w"] > guess * 2
    #: The picture's own file does not take the sizes with it.
    state = client.get(f"/whiteboard/boards/{board}/thumbnail/state").json()
    webp = b"RIFF\x00\x00\x00\x00WEBPVP8 "
    stored = client.put(f"/whiteboard/boards/{board}/thumbnail?fp={state['fp']}", content=webp)
    assert stored.status_code == 200, stored.text
    assert board_thumbs.load_sizes(deps.get_config().data_dir, board)
    held = next(o for o in client.get(f"/whiteboard/?board_id={board}").json()["objects"] if o["id"] == marked["id"])
    changed = client.put(f"/whiteboard/objects/{marked['id']}", json={**held, "data": {**held["data"], "content": "Costs"}})
    assert changed.status_code == 200, changed.text
    assert _preview(client, board)["Costs"]["w"] < drawn["Budget"]["w"] / 2
    board_thumbs.forget(deps.get_config().data_dir, [board])
    assert not board_thumbs.load_sizes(deps.get_config().data_dir, board)


def test_a_fishbones_line_from_the_head_runs_along_the_spine(client):
    """A straight line from the head to a far topic ran through the causes between (L-mindmap-6650)."""
    made = client.post("/whiteboard/boards", json={"name": "Fish", "type": "map", "layout": "fishbone"}).json()
    nodes = f"/whiteboard/boards/{made['id']}/nodes"
    head = client.post(nodes, json={"kind": "topic", "text": "head", "x": 0, "y": 0}).json()
    for text, x in (("near", -200), ("far", -700)):
        client.post(nodes, json={"kind": "topic", "parent_id": head["id"], "text": text, "x": x, "y": -200})
    row = next(b for b in client.get("/whiteboard/boards").json() if b["id"] == made["id"])
    items = {i["label"]: i for i in row["preview_items"]}
    spine = items["head"]["y"] + items["head"]["h"] / 2
    along = [e for e in row["preview_edges"] if abs(e["y1"] - spine) < 0.001 and abs(e["y2"] - spine) < 0.001]
    assert len(along) == 2 and len(row["preview_edges"]) == 4
    #: And each leaves the spine under its own topic's right-hand edge.
    for name in ("near", "far"):
        right = items[name]["x"] + items[name]["w"]
        assert any(abs(e["x2"] - right) < 0.001 and 0 <= e["x1"] - right < 0.02 for e in row["preview_edges"])


def test_a_radial_maps_cross_link_bows_round_a_topic_instead_of_running_round_the_branch():
    """The column walk, which a radial or free map has no columns for, ran 2.25 times the distance (L-mindmap-6651)."""
    radial = _file("whiteboard-map-radial.js")
    code = radial[radial.index("wbMapCrossLinkLook.round = ") : radial.index("//: Where a drawn line starts and ends")]
    at = _file("whiteboard-map-notes.js")
    cubic = at[at.index("  function wbMapCubicAt(") : at.index("  function wbMapRibbonD(")]
    got = _node_js(
        "const wbMapCrossLinkLook = {}, wbMapConcealed = () => new Set(), wbMapGapDepth = () => 40;\n"
        "const wbMapNodeSize = () => ({w: 100, h: 40});\n"
        "const nodes = [{id: 1, x: 0, y: 300}, {id: 2, x: 0, y: 0}, {id: 3, x: 600, y: 0}, {id: 4, x: 300, y: 0}];\n"
        "const index = {nodes, roots: [nodes[0]], byId: new Map(nodes.map((n) => [n.id, n]))};\n"
        "let wbMapCrossLinkMemo;\n"
        f"{cubic}\n{code}\n"
        "const draw = (layout) => { wbMapCrossLinkMemo = {};\n"
        "  return wbMapCrossLinkLook.round(nodes[1], nodes[2], index, layout, 'M100 20L600 20'); };\n"
        "const free = draw('free');\n"
        "const n = free.match(/-?[\\d.]+/g).map(Number);\n"
        "const p = [0, 2, 4, 6].map((i) => ({x: n[i], y: n[i + 1]}));\n"
        "let length = 0, last = p[0], through = 0;\n"
        "for (let i = 1; i <= 100; i++) { const q = wbMapCubicAt(i / 100, ...p); length += Math.hypot(q.x - last.x, q.y - last.y);\n"
        "  through += q.x > 300 && q.x < 400 && q.y > 0 && q.y < 40; last = q; }\n"
        "console.log(JSON.stringify({radial: draw('radial') === free, cubic: /^M[^LQ]+C[^LQ]+$/.test(free), through,\n"
        "  ratio: length / Math.hypot(p[3].x - p[0].x, p[3].y - p[0].y), tree: /Q/.test(draw('tree-right') || 'Q')}))"
    )
    assert got["radial"] and got["cubic"] and got["tree"]
    assert got["through"] == 0
    assert got["ratio"] < 1.4
