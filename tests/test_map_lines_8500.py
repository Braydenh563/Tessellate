"""Source text: the menu, the paste, the export and the Enter key need a laid-out page, so their wiring is read here and
driven in a browser by scratchpad/ui-sweeps/mapline.js and maplines.js; the drawing itself runs in a node `vm`.

L-mindmap-8500, 8501, 8502, 8450: the lines taper plainly, have six styles that a branch hands down, take no
focus ring, and a map made from a note leaves the hashtags out of its title.
"""

from __future__ import annotations

import json
import re
import subprocess
import tempfile
from pathlib import Path

import pytest

from tessellate.api.wb_preview import LINE_SHAPES, LINE_STYLES
from tests._app_js import frontend_text
from tests._things import in_context
from tests.test_map_ribbon_tenth import HARNESS, needs_node

BODY = r"""
wbMapNodeSize = () => ({ w: 120, h: 36 });
const topic = (id, parent_id, x, y, data = {}) => ({ id, parent_id, x, y, kind: "topic", data });
const map = (theme, more = {}) => {
  window.wbMapState = { theme, layout: "tree-both" };
  wbState.objects = [
    topic(1, null, 0, 0), topic(2, 1, 300, 90, more[2]), topic(3, 2, 600, 150, more[3]), topic(4, 3, 900, 200, more[4]), topic(5, 1, 300, -90),
  ];
  wbMapCache.looks = null;
  wbMapLevels(wbMapIndex());
  return wbState.objects;
};
//: How wide the band is at its thick and its thin end: the first and last pair of its two sides.
const ends = (rows, id) => {
  const child = rows.find((o) => o.id === id);
  const d = wbMapRibbonD(rows.find((o) => o.id === child.parent_id), child, "tree-both");
  const n = d.match(/-?\d+(?:\.\d+)?/g).map(Number);
  const at = [];
  for (let i = 0; i + 1 < n.length; i += 2) at.push([n[i], n[i + 1]]);
  const near = (x) => at.filter((p) => Math.abs(p[0] - x) < 1.5).map((p) => p[1]);
  const xs = at.map((p) => p[0]);
  const span = (ys) => Math.max(...ys) - Math.min(...ys);
  return [span(near(Math.min(...xs))), span(near(Math.max(...xs)))];
};
const taper = {};
for (const hierarchy of ["calm", "classic", "outline", "boxed", "flat"]) {
  const rows = map({ hierarchy });
  taper[hierarchy] = [2, 3, 4].map((id) => ends(rows, id));
}
const line = (rows, id) => { const o = rows.find((r) => r.id === id); return [wbMapRibbonD.line(o), wbMapThemedData(o).edge_style || ""].join(" ").trim(); };
const all = (rows) => [2, 3, 4, 5].map((id) => line(rows, id));
const down = all(map({}, { 2: { branch_line: "dashed elbow" } }));
const nearest = all(map({ edge_line: "double" }, { 2: { branch_line: "dashed" }, 3: { branch_line: "hand" } }));
const own = all(map({}, { 2: { branch_line: "dashed" }, 3: { edge_line: "dotted" } }));
const old = all(map({}, { 3: { edge_dashed: true } }));
const rows = map({}, { 2: { edge_line: "hand" } });
const draw = () => wbMapRibbonD.drawn(rows[0], rows[1], "tree-both", "M60 18 C180 18 180 108 300 108");
const steady = draw() === draw();
__out({ taper, down, nearest, own, old, steady, wobble: draw().length > 60, words: wbMapLineWords.names });
"""


@pytest.fixture(scope="module")
def drawn() -> dict:
    with tempfile.TemporaryDirectory() as tmp:
        parts = {"h.js": in_context(HARNESS), "map.js": frontend_text("whiteboard-map.js"), "body.js": BODY}
        for name, text in parts.items():
            (Path(tmp) / name).write_text(text, encoding="utf-8")
        out = subprocess.run(["node", *(str(Path(tmp) / n) for n in parts)], capture_output=True, text=True, timeout=120)
    assert out.returncode == 0, out.stderr[-2000:]
    return json.loads(out.stdout)


@needs_node
@pytest.mark.parametrize("look", ["calm", "classic", "outline", "boxed", "flat"])
def test_a_line_leaves_the_centre_more_than_twice_as_thick_as_it_arrives(drawn, look):
    main, branch, twig = drawn["taper"][look]
    assert main[0] >= 6 and main[0] / main[1] >= 2, main
    assert branch[0] / branch[1] >= 1.9, branch
    assert twig[0] > twig[1] and twig[0] <= branch[0], twig


@needs_node
def test_a_branch_hands_its_line_down_and_the_nearest_choice_wins(drawn):
    assert drawn["down"] == ["dashed elbow", "dashed elbow", "dashed elbow", "tapered"]
    assert drawn["nearest"] == ["dashed", "hand", "hand", "double"]
    assert drawn["own"] == ["dashed", "dotted", "dashed", "tapered"]
    assert drawn["old"] == ["tapered", "dashed", "tapered", "tapered"], "a map saved before the styles reads as it did"


@needs_node
def test_a_hand_drawn_line_is_the_same_on_every_draw(drawn):
    assert drawn["steady"] and drawn["wobble"]
    assert drawn["words"]["edge_line"] == list(LINE_STYLES) and drawn["words"]["edge_style"] == list(LINE_SHAPES)


def test_every_style_has_a_small_drawing_of_its_own():
    strip = frontend_text("whiteboard-map-strip.js")
    html = (Path(__file__).parents[1] / "frontend/surfaces/library.html").read_text(encoding="utf-8")
    menu = html[html.index('id="wb-map-line-menu"') : html.index('id="wb-map-label-size"')]
    glyphs = strip[strip.index('"wb-map-edge-line": {') :]
    named = dict(re.findall(r'(\w+): "svg:([\w-]+)"', glyphs[: glyphs.index("}")]))
    assert set(named) == set(LINE_STYLES) == set(re.findall(r'value="(\w+)"', menu)) & set(LINE_STYLES)
    drawings = [re.search(rf'"{glyph}": (\[\[.*)', strip)[1] for glyph in named.values()]
    assert len(set(drawings)) == len(LINE_STYLES)


def test_the_group_of_lines_takes_no_focus():
    """An SVG group that listens for focus is a Tab stop in Chromium, and its ring was the box across the topics."""
    assert not re.search(r'addEventListener\("(focus|blur)', frontend_text("whiteboard-map-edges.js"))


def _map(client, theme=None):
    board = client.post("/whiteboard/boards", json={"name": "Lines", "type": "map", "layout": "tree-right"}).json()["id"]
    ids = []
    for i, text in enumerate(("Root", "Main", "Next", "Twig")):
        body = {"kind": "topic", "text": text, "x": i * 300, "y": i * 40, "parent_id": ids[-1] if ids else None}
        ids.append(client.post(f"/whiteboard/boards/{board}/nodes", json=body).json()["id"])
    if theme:
        saved = client.put(f"/whiteboard/boards/{board}", json={"theme": theme})
        assert saved.status_code == 200
    return board, ids


def _lines(client, board):
    row = next(b for b in client.get("/whiteboard/boards").json() if b["id"] == board)
    return sorted((e["step"], e["line"]) for e in row["preview_edges"])


def test_a_thumbnail_thins_from_trunk_to_twig_and_follows_the_maps_style(client):
    board, _ = _map(client)
    assert _lines(client, board) == [(1, "tapered"), (2, "tapered"), (3, "tapered")]
    client.put(f"/whiteboard/boards/{board}", json={"theme": {"edge_line": "dotted"}})
    assert _lines(client, board) == [(1, "dotted"), (2, "dotted"), (3, "dotted")], "a new map style is a new picture"


def test_a_thumbnail_turns_as_the_maps_lines_turn(client):
    board, _ = _map(client, {"edge_style": "elbow", "edge_line": "tapered"})
    row = next(b for b in client.get("/whiteboard/boards").json() if b["id"] == board)
    assert {e.get("shape") for e in row["preview_edges"]} == {"elbow"}
    draw = frontend_text("map-preview.js")
    assert 'edge.shape === "straight"' in draw and 'edge.shape === "elbow" ? "L" : "C"' in draw


def test_nothing_covers_the_add_button_and_no_key_is_answered_twice():
    """A grip over the + took the tap (390 and 1440); Enter on a Library card opened the map and added a topic to it."""
    ways = frontend_text("whiteboard-map-chrome.js")
    assert "wbSyncMapEdgeHandles.under(id)" in ways and 'classList.toggle("is-under"' in ways
    assert re.search(r"\.wb-map-edge-grips > \.is-under:not\(\.is-dragging\) \{\s*visibility: hidden", frontend_text("css/library-lazy.css"))
    assert "if (e.defaultPrevented && !wbInstances.container()?.contains(e.target)) return;" in frontend_text("whiteboard-menus.js")
    assert "ctx.colors?.get(d.id) || wbMapCache.accentInk" in frontend_text("whiteboard-drag.js"), "a kept paint would keep the old theme's ink"


def test_a_branch_line_is_saved_and_goes_out_and_comes_back(client):
    board, ids = _map(client)
    said = {"kind": "topic", "board_id": board, "parent_id": ids[0], "x": 300, "y": 40, "data": {"content": "Main", "branch_line": "dashed elbow"}}
    saved = client.put(f"/whiteboard/objects/{ids[1]}", json=said)
    assert saved.status_code == 200
    assert _lines(client, board) == [(1, "dashed"), (2, "dashed"), (3, "dashed")]
    for fmt in ("opml", "freemind"):
        out = client.get(f"/whiteboard/boards/{board}/export", params={"format": fmt})
        assert out.status_code == 200, out.text[:300]
        assert "dashed elbow" in out.text, fmt
    bad = {**said, "data": {"content": "Main", "branch_line": "red; url(x)"}}
    saved = client.put(f"/whiteboard/objects/{ids[1]}", json=bad)
    assert saved.status_code == 422


@pytest.mark.parametrize(
    ("words", "title"),
    [
        ("Zebra protocol kickoff notes. #work\n\nDecide the vendor.", "Zebra protocol kickoff notes."),
        ("# Zebra kickoff #work #vendors\n\n- one\n- two", "Zebra kickoff"),
        ("# Call the #harbour people #work\n\n- one\n- two", "Call the harbour people"),
        ("# Paint it #3b82f6\n\n- one\n- two", "Paint it #3b82f6"),
    ],
)
def test_a_map_from_a_note_leaves_the_hashtags_out_of_its_title(client, words, title):
    note = client.post("/entries", json={"content": words}).json()
    made = client.post(f"/whiteboard/maps/from-note/{note['id']}", json={})
    assert made.status_code in (200, 201), made.text[:300]
    assert made.json()["title"] == title


def _css_width(classes: str) -> float:
    """The stroke width the sheet gives a line with these classes: most classes wins, then the later rule."""
    names = {f"wb-map-edge{'-' + word if word else ''}" for word in ["", *classes.split()]}
    best = (0, 0, None)
    text = re.sub(r"/\*.*?\*/", "", frontend_text("css/library-lazy.css"), flags=re.S)
    for at, rule in enumerate(re.finditer(r"(?:(?<=[{}])|\A)([^{}]+)\{([^{}]*)\}", text)):
        width = re.search(r"stroke-width:\s*([\d.]+)", rule[2])
        for selector in re.split(r",(?![^(]*\))", rule[1]) if width else ():
            if not re.fullmatch(r"(\.wb-map-edge[\w-]*|:is\((\.wb-map-edge[\w-]*,? ?)+\))+", selector.strip()):
                continue
            either = re.findall(r":is\(([^)]*)\)", selector)
            plain = re.findall(r"\.([\w-]+)", re.sub(r":is\([^)]*\)", "", selector))
            if set(plain) <= names and all(names & set(re.findall(r"\.([\w-]+)", one)) for one in either):
                best = max(best, (len(plain) + len(either), at, float(width[1])))
    return best[2]


@pytest.mark.parametrize("style", ["", "main", "dotted", "dashed", "double", "hand"])
def test_thin_and_thick_reach_every_style(style):
    thin, normal, thick = (_css_width(f"{style} {width}") for width in ("thin", "", "thick"))
    assert thin < normal < thick, (style, thin, normal, thick)


def test_an_exported_line_keeps_its_dots_and_its_arrowhead():
    source = frontend_text("js/whiteboard-export.js")
    assert "wbExportLine(edge, clone, look)" in source.split("mapEdges() {")[1].split("return out;")[0]
    body = source.split("function wbExportLine(")[1].split("\n  }\n")[0]
    assert '"linecap", "linejoin"' in body and "look.markerEnd" in body and "getPointAtLength" in body


def test_a_toolbar_button_reached_by_keyboard_keeps_enter():
    source = frontend_text("js/whiteboard-menus.js")
    guard = source.index("button:focus-visible")
    assert guard < source.index("wbMapAddSibling(mapNode.id, { above: e.shiftKey })")


def test_a_copied_topic_is_pasted_once_with_its_look():
    paste = frontend_text("js/whiteboard-map.js").split('document.addEventListener("paste"')[1].split("wbMapPasteWithChip")[0]
    assert "wbClipboard.stamp" in paste, "the board's own copy is pasted as words as well"
    assert "wbMapCopyBranch.paste(clip.items, under.id)" in frontend_text("js/whiteboard-clipboard.js")


def test_topics_copied_with_their_parent_stay_under_it():
    source = frontend_text("js/whiteboard-map-record.js")
    start = source.index("async function wbMapPasteTopics(")
    paste = source[start : source.index("\n});", start) + 2]
    script = f"""
    const under = {{}}; let id = 100;
    Object.assign(globalThis, {{
      wbMapLabel: (p) => p.text, wbMapCopiedLook: () => ({{}}), wbSaveMany: async () => {{}}, wbMapTidy: async () => {{}},
      renderWhiteboardNow() {{}}, selectWbItem() {{}},
      wbMapCreateNode: async ({{ parentId, text }}) => {{ id += 1; under[text] = [id, parentId]; return {{ id, data: {{}} }}; }},
    }});
    {paste}
    const topic = (n, parent) => ({{ key: `object:${{n}}`, parent: parent ? `object:${{parent}}` : "", payload: {{ kind: "topic", text: `t${{n}}` }} }});
    wbMapPasteTopics([topic(3, 2), topic(2, 1), topic(4, 9)], 7).then(() => console.log(JSON.stringify(under)));"""
    done = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True, timeout=60)
    got = json.loads(done.stdout)
    assert got["t2"][1] == 7 and got["t4"][1] == 7 and got["t3"][1] == got["t2"][0]


def test_a_map_wide_line_style_replaces_the_old_dashed():
    patch = frontend_text("js/whiteboard-map-theme.js").split("wbMapLevelLooks.patch = ")[1][:400]
    assert '"edge_line" in patch' in patch and "edge_dashed: null" in patch


def test_the_buttons_step_aside_for_the_bend_grip_by_the_nearer_way() -> None:
    """L-mindmap-8503: the grip was hidden under the +, so a short line could not be bent or straightened by it."""
    ways = frontend_text("whiteboard-map-chrome.js")
    fn = ways[ways.index("wbSyncMapEdgeHandles.stepAside = "):]
    fn = fn[:fn.index("\n};") + 3]
    script = """
const wbSyncMapEdgeHandles = {}, wbInstances = { container: () => null }; let k = 1;
const d3 = { zoomTransform: () => ({ k }) };
%s
const moved = (zoom, top, was, flow) => {
  k = zoom;
  const column = { style: { marginTop: was }, parentElement: { dataset: { flow } },
    getBoundingClientRect: () => ({ left: 0, right: 28, top: 100, bottom: 160, height: 60 }) };
  wbSyncMapEdgeHandles.stepAside(column, top === null ? null : { left: 5, right: 17, top, bottom: top + 12, width: 12 });
  return column.style.marginTop;
};
process.stdout.write(JSON.stringify([moved(1, 92, ""), moved(2, 156, ""), moved(1, 40, ""), moved(1, 92, "", "down"), moved(1, null, "6px")]));
""" % fn
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30, check=True).stdout
    assert json.loads(out) == ["6px", "-3px", "", "", ""]
