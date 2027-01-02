"""Perf audit 2026-12-12, board rows (L-general-491 to 497): each test names the cost it keeps out."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from tessellate.core import deps


@pytest.fixture()
def board_client(app_state):
    from tessellate.api.app import create_app
    from tests.fakes import FakeEmbeddingService, FakeOllama

    deps.override_ai(ollama=FakeOllama(running=False), embeddings=FakeEmbeddingService(available=False))
    return TestClient(create_app())


def test_a_board_object_goes_out_without_its_unset_fields(board_client):
    # L-general-491: ~115 explicit nulls per object made a 300-card board 578 KB.
    made = board_client.post(
        "/whiteboard/objects",
        json={"kind": "text", "data": {"content": "Card"}, "x": 1, "y": 2, "width": 240, "height": 80},
    )
    assert made.status_code == 201, made.text
    assert made.json()["data"] == {"content": "Card"}
    obj = board_client.get("/whiteboard/").json()["objects"][0]
    assert obj["data"] == {"content": "Card"}
    # The row's own columns stay, null included: the client reads `group_id === null`.
    assert obj["group_id"] is None and obj["parent_id"] is None


def test_a_moved_object_is_saved_by_its_place_alone(board_client):
    # L-general-492: a 300-card nudge sent every card's data again (654 KB).
    made = board_client.post(
        "/whiteboard/objects",
        json={"kind": "text", "data": {"content": "Card", "color": "#ffcc00"}, "x": 1, "y": 2, "width": 240, "height": 80},
    ).json()
    other = board_client.post(
        "/whiteboard/objects", json={"kind": "text", "data": {"content": "Two"}, "x": 5, "y": 5, "width": 240, "height": 80}
    ).json()
    place = {"id": made["id"], "x": 41, "y": 2, "z": 0, "width": 240, "height": 80, "rotation": None, "group_id": None}
    both = {"places": [place, {**place, "id": other["id"], "x": 45, "y": 5}]}
    assert board_client.put("/whiteboard/items/save-many", json=both).json() == {"saved": 2}
    by_id = {o["id"]: o for o in board_client.get("/whiteboard/").json()["objects"]}
    assert by_id[made["id"]]["x"] == 41 and by_id[made["id"]]["data"] == {"content": "Card", "color": "#ffcc00"}
    assert by_id[other["id"]]["x"] == 45 and by_id[other["id"]]["data"] == {"content": "Two"}
    # An id named as a whole object and as a place is still one item saved twice.
    twice = {"objects": [{**made, "x": 50}], "places": [place]}
    assert board_client.put("/whiteboard/items/save-many", json=twice).status_code == 422
    assert board_client.put("/whiteboard/items/save-many", json={"places": [{**place, "id": 999999}]}).status_code == 404


def test_the_client_sends_unchanged_objects_as_places():
    from tests._app_js import frontend_text

    js = frontend_text("whiteboard-items.js")
    batch = js[js.index("async function wbSaveManyBatch(") : js.index("function wbSaveRow(")]
    assert "places: []" in batch and "wbSaveManyBatch.sent?.get(item) === text" in batch
    assert "delete row.data" in batch
    assert "wbSaveMany.mark(res.objects)" in frontend_text("whiteboard-boards.js")


def _node(script: str) -> dict:
    import json
    import shutil
    import subprocess

    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    got = subprocess.run([node, "-e", script], capture_output=True, text=True, timeout=30)
    assert got.returncode == 0, got.stderr
    return json.loads(got.stdout)


def test_select_all_reads_the_selection_once_per_change():
    """L-general-493: Ctrl+A on 300 cards blocked 1,275 ms: four callers each rebuilt the
    entries (a find and a layout read per item) and every element was a page-wide
    `querySelector`. One selection change now reads each item's box once."""
    from tests._app_js import frontend_text

    js = frontend_text("whiteboard-arrange.js")
    fn = js[js.index("function wbSelectionEntries() {") : js.index("//: Moves one item by (dx, dy)")]
    out = _node(
        """
let calls = 0;
const wbMultiSelection = new Set(["object:1", "object:2", "node:3"]);
const WB_LIST_BY_KIND = { object: "objects", node: "nodes" };
const wbState = { objects: [{ id: 1, x: 0 }, { id: 2, x: 5 }], nodes: [{ id: 3, x: 9 }] };
function wbItemBBox(kind, item) { calls++; return { minX: item.x }; }
""" + fn + """
const lists = wbSelectionEntries.once(() => [wbSelectionEntries(), wbSelectionEntries(), wbSelectionEntries()]);
const out = { inPass: calls, ids: lists.map((l) => l.map((e) => e.id)), cleared: wbSelectionEntries.pass };
calls = 0; wbSelectionEntries(); wbSelectionEntries();
out.outside = calls;
process.stdout.write(JSON.stringify(out));
"""
    )
    assert out["inPass"] == 3 and out["outside"] == 6, out
    assert out["ids"] == [[1, 2, 3]] * 3 and out["cleared"] is None
    bar = frontend_text("whiteboard-bar.js")
    highlight = bar[bar.index("function wbApplySelectionHighlight() {") : bar.index("function selectWbItem(")]
    assert "wbSelectionEntries.once(wbApplySelectionHighlight)" in highlight
    assert "wbItemElement(kind, id)" in highlight and "WB_SELECTOR_BY_KIND[key" not in highlight
    handles = frontend_text("whiteboard-handles.js")
    box = handles[handles.index("function wbEntryBox(entry) {") : handles.index("function wbEntryOutlineBox(")]
    assert "document.querySelector" not in box


def test_a_nudge_moves_cards_in_place_without_a_board_render():
    """L-general-494: each arrow nudge of 300 selected cards re-rendered the whole board
    (renderWhiteboard 1,421 ms over five). Cards and objects now take their new transform
    where they are drawn, and the chrome is rebuilt once, when the burst is saved; a shape
    in the set still renders."""
    from tests._app_js import frontend_text

    js = frontend_text("whiteboard-arrange.js")
    start = js.index("async function wbFlushNudge() {")
    fn = js[start : js.index("\n}\n", js.index("function wbNudgeSelection(", start)) + 3]
    script = """
const log = { renders: 0, highlights: 0, saved: 0, chrome: [] };
const els = { "object:1": { style: {} }, "node:2": { style: {} } };
let wbNudgeBurst = null, wbMultiSelection = new Set(), wbSelectedItem = null, KIND = "object";
const wbStacks = { undo: [] }, wbFmtState = {}, WB_NUDGE_BURST_MS = 5;
const WB_LIST_BY_KIND = { object: "objects", node: "nodes", sketch: "sketches" };
const WB_KIND_INFO = new Proxy({}, { get: () => ({ payload: (i) => ({ x: i.x }) }) });
const wbState = { objects: [{ id: 1, x: 0, y: 0 }], nodes: [{ id: 2, x: 10, y: 0 }], sketches: [] };
const wbIsMap = () => false, wbMultiKey = (k, id) => `${k}:${id}`;
const wbPushUndo = (e) => wbStacks.undo.push(e);
const wbItemElement = (k, id) => els[`${k}:${id}`];
const wbItemTransform = (d) => `translate(${d.x}px, ${d.y}px)`;
const wbLinkSketchIndex = () => new Map(), wbLinkedSketchesFor = () => [], wbUpdateLinkedSketches = () => {};
const wbApplyBulkMove = { chrome: (dx, dy) => log.chrome.push([dx, dy]) };
const wbQueueSelectionBar = () => {}, wbScheduleCull = () => {};
const wbScheduleRender = () => log.renders++;
const wbApplySelectionHighlight = () => log.highlights++;
const wbSaveMany = async () => { log.saved++; };
function wbSelectionEntries() {
  return [...wbMultiSelection].map((key) => {
    const [kind, id] = key.split(":");
    const item = wbState[WB_LIST_BY_KIND[kind]].find((i) => i.id === Number(id));
    return { kind, id: Number(id), item, bbox: { minX: item.x } };
  });
}
""" + fn + """
(async () => {
  wbMultiSelection = new Set(["object:1", "node:2"]);
  wbNudgeSelection(1, 0); wbNudgeSelection(1, 0); wbNudgeSelection(0, 2);
  const moved = { renders: log.renders, transform: els["object:1"].style.transform, node: els["node:2"].style.transform, chrome: log.chrome.slice() };
  await wbFlushNudge();
  moved.highlights = log.highlights; moved.saved = log.saved; moved.reset = log.chrome.at(-1);
  wbState.sketches.push({ id: 3, data: "{}" });
  wbMultiSelection = new Set(["object:1", "sketch:3"]);
  globalThis.wbSketchParsedData = () => null;
  wbNudgeSelection(1, 0);
  moved.sketchRenders = log.renders;
  clearTimeout(wbNudgeBurst.timer);
  process.stdout.write(JSON.stringify(moved));
})();
"""
    out = _node(script)
    assert out["renders"] == 0, out
    assert out["transform"] == "translate(2px, 2px)" and out["node"] == "translate(12px, 2px)"
    assert out["chrome"] == [[1, 0], [2, 0], [2, 2]] and out["reset"] == [0, 0]
    assert out["highlights"] == 1 and out["saved"] == 1
    assert out["sketchRenders"] == 1


def test_the_thumbnail_is_not_drawn_again_for_an_unchanged_board():
    """L-general-496: a selection or a pan marks the thumbnail, and each flush drew the whole
    board for export (265-524 ms on 300 cards) before the server said its picture was current.
    An unchanged board is now not drawn; a changed one, or a renamed card, still is."""
    from tests._app_js import frontend_text

    js = frontend_text("whiteboard-thumbs.js")
    fn = js[js.index("function wbThumbBoardId() {") : js.index("//: It watches the board canvas")]
    out = _node(
        """
globalThis.window = { currentBoardId: 7 };
const document = { documentElement: { dataset: { mode: "light" } } };
let builds = 0, cardText = "Plan";
const WB_THUMB = { width: 480, maxHeight: 960, quality: 0.6, delayMs: 3000, maxBytes: 60 * 1024 };
const wbThumbState = { timer: null, pending: null, busy: false, drawn: null };
const wbState = { nodes: [{ id: 1, x: 0 }], sketches: [], objects: [{ id: 2, x: 0, data: { content: "a" } }] };
const wbMapTheme = () => ({}), wbMapLayout = () => "tree", wbMapLevelLooks = { calm: () => false };
const wbInstances = { container: () => ({ offsetParent: {} }), queryAll: () => [{ textContent: cardText }] };
const wbBuildExportSvg = () => { builds++; return { svg: "<svg/>", width: 100, height: 50 }; };
const apiJson = async () => ({ stored: "fp", fp: "fp" });
const api = async () => ({});
const wbRasterizeSvg = async () => ({ type: "image/webp", size: 10 });
""" + fn + """
(async () => {
  const flush = async () => { wbThumbState.pending = 7; await wbThumbFlush(); return builds; };
  const out = { first: await flush(), again: await flush() };
  wbState.objects[0].x = 5;
  out.moved = await flush();
  cardText = "Renamed";
  out.renamed = await flush();
  out.still = await flush();
  document.documentElement.dataset.mode = "dark";
  out.dark = await flush();
  process.stdout.write(JSON.stringify(out));
})();
"""
    )
    assert out == {"first": 1, "again": 1, "moved": 2, "renamed": 3, "still": 3, "dark": 4}, out
