"""Source text: the gestures end inside d3 handlers no unit test drives, so each is lifted and run in node.

Board, map and graph gestures found broken by driving the app in long mixed
sequences (2026-12-22). Each test lifts the function that was wrong and runs it on the case that broke it."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

JS = Path(__file__).resolve().parents[1] / "frontend" / "js"


def _function(file: str, name: str) -> str:
    text = (JS / file).read_text(encoding="utf-8")
    start = text.index(f"function {name}(")
    line = text.rindex("\n", 0, start) + 1
    indent = text[line : line + len(text[line:]) - len(text[line:].lstrip(" "))]
    return text[line : text.index(f"\n{indent}}}", start) + len(indent) + 2]


def _node(script: str) -> object:
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True)
    return json.loads(out.stdout)


def _drop(target_id: int, alone: bool) -> dict:
    return _node(f"""
    const window = {{}}, calls = [];
    const wbMapDragLayer = {{ close() {{}} }}, wbMapSiblingSlotAt = () => null;
    const wbTrashTake = () => false, wbClearAlignmentGuides = () => {{}}, wbMapClearDropTarget = () => {{}};
    const wbEndGesture = (g) => g.cancelled;
    const wbSaveBulkMove = async () => calls.push("save");
    const wbMapTransplant = async (d, id) => calls.push("move " + id);
    {_function("whiteboard-items-drag.js", "backFromOwnParent")}
    {_function("whiteboard-items-drag.js", "objDragEnd")}
    const d = {{ id: 2, parent_id: 1, x: 0, y: 0, _dropTarget: {{ id: {target_id} }}, _dragAlone: {json.dumps(alone)}, _bulkOrigin: new Map() }};
    d._gesture = {{ restore() {{ d.x = 320; d.y = 170; }} }};
    objDragEnd.call({{}}, {{}}, d).then(() => console.log(JSON.stringify({{ x: d.x, y: d.y, calls }})));
    """)


def test_a_branch_dropped_on_its_own_parent_goes_back_where_it_was() -> None:
    """It was saved at the parent's place, covering it, and Undo had no step to take it back."""
    assert _drop(1, alone=False) == {"x": 320, "y": 170, "calls": []}


def test_a_drop_on_another_topic_or_a_topic_dragged_alone_still_moves() -> None:
    assert _drop(3, alone=False)["calls"] == ["save", "move 3"]
    assert _drop(1, alone=True)["calls"] == ["save", "move 1"]


def test_an_alt_drag_with_nothing_to_copy_asks_the_server_for_nothing() -> None:
    """Alt-dragging a map topic posted `items: []`: a 422 and an error toast over a move that had worked."""
    got = _node(f"""
    const window = {{ currentBoardId: 1 }}, calls = [], WB_PASTE_MAX = 500, wbState = {{ objects: [], sketches: [] }};
    const apiJson = async (path) => {{ calls.push(path); return {{ objects: [], sketches: [] }}; }};
    {_function("whiteboard-gesture.js", "wbCreateCopies")}
    wbCreateCopies([], 0, 0).then((made) => console.log(JSON.stringify({{ made, calls }})));
    """)
    assert got == {"made": [], "calls": []}


def test_a_document_opened_from_the_graph_a_card_or_a_new_link_brings_its_page_up() -> None:
    """`openDocument` alone loads the page behind the tab in view, so a click on a document node did nothing to see."""
    got = _node(f"""
    const calls = [], openDocumentFromNote = (id) => calls.push(id), openDocument = () => calls.push("hidden");
    {_function("graph-canvas-card.js", "gcOpenNodeTarget")}
    gcOpenNodeTarget({{ id: "document:7", type: "document" }});
    console.log(JSON.stringify(calls));
    """)
    assert got == [7]
    for file in ("markdown.js", "editor-inline-ai.js"):
        assert "openDocumentFromNote(doc.id)" in (JS / file).read_text(encoding="utf-8")


def test_enter_on_the_graph_does_what_a_click_does_there() -> None:
    """Enter on a category in Tree, Radial and Arc opened an empty note popup over a 422 for `/entries/group:...`."""
    got = _node(f"""
    const calls = [], on = {{}};
    const box = {{ dataset: {{}}, setAttribute() {{}}, addEventListener: (type, run) => {{ on[type] = run; }}, matches: () => false }};
    const document = {{ getElementById: () => box }};
    const node = {{ id: "group:Work", isGroup: true, category: "Work" }}, graphNodesRef = [node];
    const graphKeyboardId = node.id, traceModeActive = false, gcTab = {{ kbCat: null }};
    const graphNodeById = () => node, graphKeyboardZoomPan = () => false, graphPopupShows = () => false;
    const graphNodeScreenPoint = () => ({{ clientX: 1, clientY: 2 }});
    const openGraphPopup = () => calls.push("note popup");
    const GraphCanvasKit = {{ gcClickNode: (event, hit) => calls.push("click " + hit.id) }};
    {_function("graph-render.js", "initGraphKeyboard")}
    initGraphKeyboard();
    on.keydown({{ key: "Enter", target: null, preventDefault() {{}} }});
    console.log(JSON.stringify(calls));
    """)
    assert got == ["click group:Work"]


def _focus_map(kept: str, came_from: str) -> list:
    return _node(f"""
    const lit = [], on = {{}};
    const box = {{ dataset: {{}}, setAttribute() {{}}, addEventListener: (type, run) => {{ on[type] = run; }}, matches: () => true }};
    const document = {{ getElementById: () => box }};
    const graphNodesRef = [{{ id: 1 }}, {{ id: 2 }}], graphKeyboardId = {kept};
    const graphNodeById = (id) => graphNodesRef.find((n) => n.id === id), focusGraphNode = (n) => lit.push(n.id);
    {_function("graph-render.js", "initGraphKeyboard")}
    initGraphKeyboard();
    on.focus({{ relatedTarget: {came_from} }});
    console.log(JSON.stringify(lit));
    """)


def test_the_map_lights_no_unrelated_note_when_a_panel_hands_the_focus_back() -> None:
    """Escape on a popup, the new-note form or a dialog lit the first note in the payload and dimmed the rest."""
    panel, button = "{ closest: () => ({}) }", "{ closest: () => null }"
    assert _focus_map("null", panel) == [] and _focus_map("null", "null") == []
    assert _focus_map("2", panel) == [2]
    assert _focus_map("null", button) == [1], "Tab into the map still lands on a note"


def test_the_graph_menus_hand_the_focus_back_to_the_map() -> None:
    """They left it on the menu's invisible anchor: the next arrow key opened the menu again."""
    for file, label in (("graph-canvas-select.js", '"Map actions"'), ("graph-canvas-select.js", '"Note actions"'), ("graph-canvas-regions.js", "`Actions for")):
        call = (JS / file).read_text(encoding="utf-8").split(f"openMenuAtPoint(items, {label}")[1].split("\n")[0]
        assert 'document.getElementById("graph-box")' in call


def test_a_duplicated_topic_keeps_its_words() -> None:
    """The copy read `data.text`, which no topic has, so Ctrl+D made an empty box."""
    got = _node(f"""
    const window = {{}}, wbRecorded = (_name, run) => run, node = {{ id: 2, parent_id: 1, kind: "topic", data: {{ content: "Alpha", fill: "red", order: 5, collapsed: true }} }};
    const wbMapIndex = () => ({{ byId: new Map([[1, {{}}], [2, node]]) }}), wbMapSiblingsOf = () => [node];
    const wbMapCreateNode = async ({{ text }}) => ({{ id: 3, data: {{ content: text }} }});
    const wbSaveObject = async () => {{}}, selectWbItem = () => {{}}, wbMapTidyBranch = async () => {{}}, renderWhiteboardNow = () => {{}};
    {_function("whiteboard-map-record.js", "wbMapDuplicateTopic")}
    wbMapDuplicateTopic(node).then((copy) => console.log(JSON.stringify(copy.data)));
    """)
    assert got == {"content": "Alpha", "fill": "red"}


def test_several_topics_duplicate_as_topics_not_as_loose_roots() -> None:
    got = _node(f"""
    const calls = [], wbMultiSelection = new Set(["object:2", "object:3"]);
    const wbMapMultiTopics = () => [{{ id: 2 }}, {{ id: 3 }}], wbRecordGesture = async (run) => {{ calls.push("one step"); await run(); }};
    const wbMapDuplicateTopic = async (t) => {{ calls.push("copy " + t.id); return {{ id: t.id + 10 }}; }};
    const clearWbSelection = () => wbMultiSelection.clear(), wbMultiKey = (kind, id) => `${{kind}}:${{id}}`;
    const renderWhiteboardNow = () => {{}}, wbCopyableSelection = () => calls.push("loose copy");
    {_function("whiteboard-place.js", "wbDuplicateSelection")}
    wbDuplicateSelection().then(() => console.log(JSON.stringify({{ calls, selected: [...wbMultiSelection] }})));
    """)
    assert got == {"calls": ["one step", "copy 2", "copy 3"], "selected": ["object:12", "object:13"]}


def test_a_branch_brought_back_by_undo_keeps_its_place_among_its_siblings() -> None:
    """It came back with a new id and siblings sort by id, so the next tidy or reopen put it last."""
    got = _node(f"""
    const window = {{ currentBoardId: 1 }}, sent = [], wbState = {{ objects: [] }};
    let next = 90;
    const apiJson = async (path, init) => {{
      const body = JSON.parse(init.body);
      if (init.method === "PUT") sent.push(body.data);
      return {{ id: init.method === "POST" ? next++ : 0, kind: "topic", data: {{}}, ...body }};
    }};
    const wbMapRestoreLinks = async () => {{}}, wbRestoreLinks = async () => new Map(), wbRemapUndoIds = () => {{}};
    {_function("whiteboard-map-tidy.js", "wbMapRestoreRows")}
    const rows = [{{ id: 5, parent_id: 1, kind: "topic", data: {{ content: "a" }} }}, {{ id: 6, parent_id: 5, kind: "topic", data: {{ content: "b", order: 2.5 }} }}];
    wbMapRestoreRows(rows).then(() => console.log(JSON.stringify(sent.map((d) => d.order))));
    """)
    assert got == [5, 2.5]


def test_a_renamed_topic_that_grew_makes_room_in_the_renames_own_undo_step() -> None:
    """A long name wrapped over the topics below it and hid them until the map was opened again."""
    source = (JS / "whiteboard-map-record.js").read_text()
    start = source.index("wbMapTidy.makeRoom = async function (node, step) {")
    body = source[start : source.index("\n  };\n", start) + 5]
    got = _node(f"""
    const row = (id, y) => ({{ id, y, x: 0, parent_id: 1 }});
    const live = row(2, 0), below = row(3, 60), saved = [];
    const wbState = {{ objects: [live, below] }};
    const step = {{ action: "move", kind: "object", id: 2, before: "old name" }};
    const wbStacks = {{ depth: 0, undo: [step] }};
    const wbIsMap = () => true, wbMapLaysOut = () => true, wbMapTidyBranchScope = () => null, renderWhiteboardNow = () => {{}};
    const wbMapTidyOrigin = () => new Map([["a", {{ kind: "object", id: 2, item: live, x: 0, y: -50 }}], ["b", {{ kind: "object", id: 3, item: below, x: 0, y: 200 }}]]);
    const wbApplyBulkMove = (origin) => {{ for (const e of origin.values()) e.item.y = e.y; }};
    const wbSaveBulkMove = async (origin) => saved.push(...[...origin.values()].map((e) => e.id));
    const WB_KIND_INFO = {{ object: {{ payload: (o) => o.y }} }};
    const wbPushUndo = (e) => wbStacks.undo.push(e), wbSaveObject = () => {{}}, wbMapTidy = {{}};
    {body}
    wbMapTidy.makeRoom(live, step).then(() => console.log(JSON.stringify([below.y, saved, wbStacks.undo.map((e) => e.entries.map((m) => [m.id, m.before]))])));
    """)
    assert got == [200, [2, 3], [[[3, 60], [2, "old name"]]]]


def test_a_rename_asks_for_room_only_when_the_topics_height_changed() -> None:
    """And never while a press is down, or the topic being pressed would move from under it."""
    source = (JS / "whiteboard-map-node.js").read_text()
    start = source.index("wbBuildMapNode.rename = function (text, live, edited) {")
    body = source[start : source.index("\n};\n", start) + 4]
    got = _node(f"""
    let pressed = false, asked = 0, release = null;
    const wbBuildMapNode = {{}}, text = {{}}, wbMapNodeSizeCache = new Map([[2, 44]]), out = [];
    const wbMapInlineText = (el, words) => {{ el.offsetHeight = words.length > 20 ? 73 : 44; }}, wbSaveObject = () => {{}};
    const wbStacks = {{ undo: [] }}, wbMapCache = {{ defer: (fn) => fn() }}, wbMapTidy = {{ makeRoom: () => {{ asked += 1; }} }};
    const document = {{ querySelector: () => (pressed ? {{}} : null) }}, window = {{ addEventListener: (_name, fn) => {{ release = fn; }} }};
    {body}
    const live = {{ id: 2, data: {{ content: "Short" }} }};
    wbBuildMapNode.rename(text, live, "Other"); out.push(asked);
    wbBuildMapNode.rename(text, live, "A name long enough to wrap"); out.push(asked, wbMapNodeSizeCache.size);
    pressed = true; wbBuildMapNode.rename(text, live, "Short"); out.push(asked);
    release(); out.push(asked, live.data.content);
    console.log(JSON.stringify(out));
    """)
    assert got == [0, 1, 0, 1, 2, "Short"]


def test_a_turned_item_resizes_along_its_own_sides_and_keeps_the_far_side_still() -> None:
    """A turned sticky grew away from the pointer, and the corner opposite the grip slid with it."""
    got = _node(f"""
    {_function("whiteboard-handles.js", "wbKeepAspect")}
    {_function("whiteboard-handles.js", "wbResizeBox")}
    const corner = (b, turn, sx, sy) => {{
      const a = (turn * Math.PI) / 180, x = (sx * b.w) / 2, y = (sy * b.h) / 2;
      return [b.x + b.w / 2 + x * Math.cos(a) - y * Math.sin(a), b.y + b.h / 2 + x * Math.sin(a) + y * Math.cos(a)];
    }};
    const out = [];
    for (const turn of [30, 90, 200]) {{
      const start = {{ x: 100, y: 50, w: 200, h: 80, turn }};
      const box = wbResizeBox(start, "se", 12, 9, false, false, 1);
      const [gx, gy] = corner(start, turn, 1, 1), [nx, ny] = corner(box, turn, 1, 1);
      const [fx, fy] = corner(start, turn, -1, -1), [mx, my] = corner(box, turn, -1, -1);
      out.push([nx - gx, ny - gy, mx - fx, my - fy].map((v) => Math.round(v * 100) / 100 + 0));
    }}
    console.log(JSON.stringify(out));
    """)
    assert got == [[12, 9, 0, 0]] * 3


def test_letters_typed_while_a_new_box_is_being_saved_land_in_it() -> None:
    """The editor opens after the save; the first letters were lost, and each one switched tools."""
    got = _node(f"""
    let wbMapTypeahead = null, saved = null, blurred = 0;
    const el = {{ textContent: "", dispatchEvent() {{}}, blur() {{ blurred += 1; }} }};
    const wbCreateObject = () => new Promise((done) => {{ saved = done; }});
    const wbSelectToolRef = null, wbInstances = {{ query: () => el }}, wbBeginTextEdit = () => {{}};
    const requestAnimationFrame = (fn) => fn(), window = {{ getSelection: () => null }};
    {_function("whiteboard-textedit.js", "wbCreateTyped")}
    (async () => {{
      let made = wbCreateTyped({{ content: "" }}, 0, 0, 10, 10);
      wbMapTypeahead.text = "Milk"; wbMapTypeahead.commit = true;
      saved({{ id: 4 }}); await made;
      const first = [el.textContent, blurred, wbMapTypeahead];
      made = wbCreateTyped({{ content: "" }}, 0, 0, 10, 10);
      saved(null); await made;
      console.log(JSON.stringify([...first, wbMapTypeahead]));
    }})();
    """)
    assert got == ["Milk", 1, None, None]
