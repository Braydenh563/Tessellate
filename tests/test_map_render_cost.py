"""A map render repaints what changed (MINDMAP_PLAN 13a, the render pass).

`scratchpad/ui-sweeps/mapperf.js` is the real gate: it opens a 500-topic map
in a real Chromium and reports what a render costs after one topic has moved,
after every topic has moved, and when nothing has. This file cannot do that,
and nothing in it should be mistaken for the measurement. What it holds is the
*shape* those numbers came from, because each of these costs reads as ordinary
code and only shows up under a profiler:

    mapperf.js, 1440x900 light       50        200        500
    one topic moved, before       22.6ms    122.6ms    534.7ms
    one topic moved, after         7.9ms     19.8ms     47.8ms
    every topic changed, after    16.6ms     53.5ms    149.1ms
    open to painted, before      314.0ms    757.0ms   2022.3ms
    open to painted, after       393.1ms    537.2ms    965.6ms

Each rule here is one of those costs. They are written against the source
because the suite cannot open a board; if one fails, the question to ask is
"what does this do per render now", not "how do I word the rule differently".
"""

from __future__ import annotations

from tests._app_js import carved_body, frontend_text
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
#: whiteboard.js and whiteboard-map.js joined: the mind map layer moved into
#: whiteboard-map.js verbatim on 2026-09-24, and the renderer and the
#: gestures that call into it stayed in whiteboard.js.
WB = "\n".join(
    frontend_text(n) for n in ("whiteboard.js", "whiteboard-map.js", "whiteboard-map-record.js")
)


_CARVED = {"renderWbObjects": ("renderWbObjects", "wbObjectsPass")}


def _body(name: str) -> str:
    """One top-level function's text, from its `function` line to the next."""
    if name in _CARVED:  # split by the size ratchet (L-whiteboard-78): host, parts and nested passes
        return carved_body(WB, *_CARVED[name])
    match = re.search(rf"^function {re.escape(name)}\(", WB, re.MULTILINE)
    assert match, f"{name} is gone; this lint is about its body"
    rest = WB[match.end() :]
    end = re.search(r"^function \w+\(", rest, re.MULTILINE)
    return rest[: end.start()] if end else rest


def _code(name: str) -> str:
    """The same, with the comment lines taken out.

    The comments beside these rules quote the very shapes the rules forbid, in
    order to say why they were forbidden, and a rule that read those would fail
    on its own explanation.
    """
    return "\n".join(
        line for line in _body(name).splitlines() if not line.lstrip().startswith("//")
    )


def test_an_object_that_has_not_changed_is_not_repainted() -> None:
    """The paint key is compared before anything is written, and the write
    path stores it: an object drawing what it already draws costs a string
    compare. Checked in order, because a key stored but never consulted, or
    consulted after the writes, is the cost this rule exists to stop."""
    body = _code("wbPaintObject")  # one object's paint, called per object by `renderWbObjects`
    compare = body.index("this._wbPaintKey === key")
    store = body.index("this._wbPaintKey = key")
    #: The unchanged branch may still move the object (a drag changes its
    #: place, not its paint), so the full write is the first one after the
    #: key is stored.
    write = body.index("this.style.transform", store)
    assert compare < store < write


def test_the_paint_key_holds_what_a_topic_draws_from_off_its_own_row() -> None:
    """A map node's colour comes from its branch, its chevron from its
    children, its badge from the subtree folded under it, its spine from the
    parent's side and everything the strip sets from the map's theme merged
    under its data. All five change while the object's own row does not, so
    all five are inputs, and a key that misses one is a node that stops
    following a change."""
    body = _code("wbObjectPaintKey")
    for reads in ("ctx.colors", "childrenOf", "wbMapSubtree", "ctx.theme", "wbMapLabel"):
        assert reads in body, f"{reads} is an input to the paint and not in the key"
    # And the one input that is deliberately left out, with the measure pass
    # below as the reason: a map node's height is its text's.
    assert "d.data?.sized ? d.height" in body


def test_every_topic_is_measured_after_the_writes_never_between_them() -> None:
    """A style write invalidates layout for the whole document, so a read
    interleaved with the writes flushes a fresh layout of the entire board:
    500 nodes cost 500 full layouts, which is where this render's
    superlinearity lived. The reads happen once, after the last write."""
    #: The writes are `wbPaintObject`, the reads `wbMeasureMapNodes`, and `renderWbObjects` runs them in that order.
    paint = _code("wbPaintObject")
    measure = _code("wbMeasureMapNodes")
    render = _code("renderWbObjects")
    assert "this.offsetHeight" not in paint and "this.offsetHeight" in measure
    assert paint.rindex("wbPaintMapNode(") > 0
    assert render.index("wbPaintObject.call(") < render.index("objectSelection.exit()") < render.index("wbMeasureMapNodes(")
    # And the same reads fill the size cache, because `wbRenderMapEdges` runs
    # next and asks for both ends of every edge.
    assert "wbMapNodeSizeCache.set(d.id" in measure


def test_a_topic_the_pass_did_not_repaint_keeps_its_own_measured_height() -> None:
    """OPEN.md's "94px" row, reproduced: a state fetched from the server hands
    every topic the server's placeholder height (120) while the element is what
    its text needs (44), and a topic this pass did not repaint took the 120
    into the size cache, so `wbMapNodeSize` was 38px out at 1440 and 12px at
    390 (`mapstrip.js`'s "first pan lands within 4px", 0 now). The element keeps
    the height it was last measured at and the cache takes that, not the
    stored one."""
    body = _code("wbMeasureMapNodes")
    assert "this._wbMeasuredH = h;" in body, "the live read must record what it measured"
    skip = body[body.index("const known = this._wbMeasuredH;") :][:500]
    assert "h: known || d.height" in skip, "the cache takes the measured height before the stored one"


def test_a_line_is_keyed_by_its_two_ends_and_updated_in_place() -> None:
    """Rebuilding the group made four SVG elements per edge and threw the
    previous four away: 499 edges is two thousand elements created and wired
    because one of them moved."""
    body = _code("wbRenderMapEdges")
    assert "replaceChildren" not in body, "the group is updated, not rebuilt"
    assert "cache.get(key)" in body
    assert "wbMapEdgeApply(" in body
    # The two things a keyed update has to do that a rebuild got for free: the
    # lines whose ends are no longer joined go, and the order stays the
    # tree's (SVG paints in document order, and mapstrip.js pairs the first
    # line with the first mid-line plus).
    #: (OPEN 813: the stale lines are dropped by `wbMapDropStale`, and before
    #: any line is placed, or one new topic moved every later line.)
    assert "wbMapDropStale(cache" in body
    assert "held.wrap || held).remove();" in _code("wbMapDropStale")
    assert "group.insertBefore(wrap" in body
    assert body.index("wbMapDropStale(cache") < body.index("group.insertBefore(wrap")
    assert body.index("wbMapDropStale(cache") < body.index("wbMapEdgeApply(")


def test_an_edge_compares_before_it_writes() -> None:
    """The same rule as an object's paint key, for the same reason: the
    comparison is a string, the write is four attributes and a path."""
    body = _code("wbRenderMapEdges")
    assert "held.paint !== geom.paint" in body
    assert "paint:" in _code("wbMapEdgeGeometry")


def test_the_link_sketches_are_parsed_once_per_capture() -> None:
    """`wbCaptureBulkMoveOrigin` is handed every topic under the one grabbed,
    and each member used to ask `wbLinkedSketchesFor` for its own lines, which
    walked and JSON.parsed every sketch on the board: members x sketches with
    a parse in the middle, before the pointer had moved."""
    body = _code("wbCaptureBulkMoveOrigin")
    assert "wbLinkSketchIndex()" in body
    assert "wbLinkedSketchesFor(id, kind, linkIndex)" in body
    # One parse per sketch in the index, and the lookup is a lookup.
    # (audit 1028 B17: through `wbParsedLink`, which holds the one parse and
    # remembers it per version of the sketch's data.)
    assert "wbParsedLink(sketch)" in _code("wbLinkSketchIndex")
    assert _code("wbParsedLink").count("JSON.parse") == 1
    assert "if (index) return index.get(" in _code("wbLinkedSketchesFor")


def test_a_link_end_is_found_by_id_not_by_scanning_the_board() -> None:
    """`wbUpdateLinkedSketches` resolves both ends of every link touching a
    moved item on every frame of the gesture, and `wbLinkItem` was a `.find`
    over the whole list: measured on mapperf.js's link fixture at 500 topics,
    a branch drag over 300 link sketches had a 183.3ms worst frame with the
    list scanned and 33.3ms with it indexed."""
    body = _code("wbLinkItem")
    assert ".find(" not in body
    assert "wbLinkItemIndex.get(list)" in body
    # Keyed on the array, so a list replaced by a filter is a fresh index, and
    # the length guard covers a push. The one case neither covers drops the
    # entry by hand.
    assert "held.size !== list.length" in body
    assert "wbForgetLinkItems(wbState.nodes);" in WB


def test_a_link_finds_its_two_paths_once_per_gesture() -> None:
    """Three document-wide queries per link per frame is thousands of walks of
    the document a second, for elements a keyed render does not replace."""
    body = _code("wbUpdateLinkedSketches")
    assert "entry.el.isConnected" in body
    #: The active board's lookup since L-whiteboard-55; still one.
    assert body.count("document.querySelector") + body.count("wbInstances.query") == 1


def test_a_synchronous_render_calls_off_the_queued_one() -> None:
    """Opening a board queues a render, renders synchronously to measure the
    nodes for the fit, and used to pay for the whole board a second time one
    frame later: lowering the flag the callback checks does not stop the
    callback."""
    assert "cancelAnimationFrame(wbRenderFrame);" in _code("renderWhiteboardNow")
    assert "wbRenderFrame = requestAnimationFrame(" in _code("wbScheduleRender")
    # The one thing that frame did which the synchronous path does not.
    assert "if (cancelled) wbUpdateSelectionBar();" in _code("renderWhiteboardNow")


def test_the_fit_reads_the_boxes_the_render_just_measured() -> None:
    """`wbContentBounds` asks `wbItemBBox` about every item on the board, so
    the fit that runs on open was 500 document walks and 500 layout reads for
    boxes the render had measured in one pass moments earlier."""
    body = _code("wbItemBBox")
    cache_at = body.index("wbMapNodeSizeCache")
    query_at = body.index('wbItemElement("object"')
    assert cache_at < query_at, "the cache has to be consulted before the DOM"


def test_the_plus_buttons_drop_the_stale_ones_before_placing_any() -> None:
    """OPEN 813: a new topic's provisional id is replaced by the server's, so
    the first render after the create has one stale button (and one stale
    line) in the slot the new one takes. Left until after the placing loop it
    made every later button look out of place and each was moved: 172 style
    invalidations and 84 nodes removed from layout on a 20-topic map."""
    body = _code("wbRenderMapEdgePluses")
    assert body.index("wbMapDropStale(cache") < body.index("layer.insertBefore(button")
    assert "wbRenderMapEdgePluses(edges, layout, only)" in _code("wbRenderMapEdges")
    assert "wbMapVisibleEdges(index, hidden)" in _code("wbRenderMapEdges")


def test_the_undo_bar_is_painted_once_a_frame_and_reads_before_it_writes() -> None:
    """OPEN 813: `wbPushUndo` repainted the status bar's undo pair inline, and
    the pair asked `boardHistoryActive` (a layout read) for the redo door after
    the undo door's writes: two layout flushes inside the add-child press, 59ms
    of 85 at 390px."""
    code = _code("wbUpdateUndoRedoButtons")
    assert "scheduleUndoBar()" in code
    assert "renderUndoBar()" not in code, "an inline repaint on the press is the flush this removed"
    status = frontend_text("status.js")
    body = status[status.index("function renderUndoBar()") :][:2200]
    assert body.index('surfaceHistory("redo")') < body.index("paintUndoDoor(undoBtn")


def test_a_closed_select_menu_is_not_rebuilt_for_an_option_that_changed() -> None:
    """OPEN 813: the board picker's option text ("N topics") is rewritten on
    every board render, and the observer rebuilt a row per board each time for
    a menu nobody had open. The opener's click rebuilds on every open."""
    src = (ROOT / "frontend" / "js" / "sheets-selects.js").read_text(encoding="utf-8")
    assert "new MutationObserver(rebuild)" not in src
    assert 'menu.classList.contains("hidden") ? syncValue() : rebuild()' in src
    assert "      rebuild();\n      if (rich || !enhanceSelect.sheet?.(menu, opener, label)) openActionMenu(menu, opener);" in src


def test_the_render_after_the_servers_answer_redraws_only_the_new_topics_lines() -> None:
    """OPEN 813: the answer to an add changes one topic's id and nothing's
    place, and the render that followed it drew every line's geometry again
    (22ms of 49 on a 200-topic map, 31ms on 200 topics' ribbons)."""
    assert "wbRenderMapEdges({ only: new Set([made.id]) });" in WB
    body = _code("wbRenderMapEdges")
    assert body.index("only.has(parent.id)") < body.index("wbMapEdgeGeometry(")
    assert "only.has(parent.id)" in _code("wbRenderMapEdgePluses")


def test_the_accent_is_read_before_the_render_writes() -> None:
    """Source text: wbMapAccentInk and renderWbObjects (L-ui-modernisation-61).

    Traced opening a 500-topic map: the first topic's paint read `--accent`
    with every topic just inserted, so the read restyled all 13,022 elements
    (180ms), and the size pass after the writes restyled them again (210ms).
    The render asks for it before its first write, while the page is clean.
    """
    assert "getComputedStyle(root)" in _code("wbMapAccentInk")
    render = _code("renderWbObjects")
    asked = render.find("if (mapIndex) wbMapAccentInk();")
    assert 0 <= asked < render.find(".data(objectData")


def test_a_line_builds_its_grips_only_when_they_can_show() -> None:
    """Source text: wbMapEdgeElement, wbSyncMapEdgeHandles and wbRenderMapEdges
    in whiteboard-map.js, plus library-lazy.css. L-ui-modernisation-61: each
    line drew eight elements (group, two paths, a waypoint grip and two end
    grips with a title each), so a 500-topic map wrote about 4,000 SVG
    elements that the first layout read restyled though none could be seen.
    The grips are built on the first hover or focus of the line, or when its
    topic is selected; until then a line is its group and two paths."""
    element = _code("wbMapEdgeElement")
    made = element.split("wbMapEdgeElement.grips")[0]
    assert "wb-map-edge-handle" not in made and "wb-map-edge-end" not in made
    assert "wbMapEdgeElement.grips = " in WB
    grips = WB.split("wbMapEdgeElement.grips = ")[1].split("\n};")[0]
    assert "wbWireMapEdgeHandle(" in grips and "wbWireMapEdgeEnd(" in grips
    assert "wbMapEdgeHandlePoint(" in grips and "wbMapEdgeEndPoints(" in grips
    # Kept on the path, so a drag frame (`wbUpdateMapEdges`) moves them.
    assert "path._wbHandle = " in grips and "path._wbEnds = " in grips
    # Selection is the route that needs no pointer.
    #: whiteboard-map-edges.js is a wrapped file since the base split, so `wbMapEdgeElement` is its own; the sync
    #: in whiteboard-map.js reaches the same builder through the shared `wbRenderMapEdges.grips` (no new global).
    assert "wbRenderMapEdges.grips = wbMapEdgeElement.grips;" in WB
    assert "wbRenderMapEdges.grips(held.wrap)" in _code("wbSyncMapEdgeHandles")
    # Hover, delegated once on the group rather than per line. No focus listener (L-mindmap-8502): the browser
    # makes a group that has one a Tab stop, and its focus ring was a box drawn across the outer topics. The
    # keyboard reaches a line's grips by selecting its topic, as above.
    render = _code("wbRenderMapEdges")
    assert '"pointerover"' in render and '"focusin"' not in render
    # Not mid-pan or mid-drag, where a sweep over the lines built dozens.
    assert "if (event.buttons) return;" in render and '"pointermove"' in render
    # A grip built under the pointer still fades in, as one that was there did.
    lazy = (ROOT / "frontend" / "css" / "library-lazy.css").read_text(encoding="utf-8")
    start = lazy.split("@starting-style")
    assert any(".wb-map-edge-group:hover .wb-map-edge-handle" in part.split("}")[0] for part in start[1:])


def _async_body(name: str) -> str:
    """An `async function`'s text, to the next left-margin function."""
    match = re.search(rf"^async function {re.escape(name)}\(", WB, re.MULTILINE)
    assert match, f"{name} is gone; this lint is about its body"
    rest = WB[match.end() :]
    end = re.search(r"^(async )?function \w+\(", rest, re.MULTILINE)
    code = rest[: end.start()] if end else rest
    return "\n".join(line for line in code.splitlines() if not line.lstrip().startswith("//"))


def test_the_open_asks_for_the_board_while_the_canvas_settles() -> None:
    """The open waited 60ms for the canvas, then asked for the board: at 500
    topics that is one round trip (50 to 70ms, phase probe) spent after a
    wait it could have overlapped. The request starts before the wait and the
    fetch takes its answer."""
    body = _async_body("openWhiteboardBoard")
    ask = body.index("apiJson(")
    assert ask < body.index("setTimeout(resolve, 60)")
    assert re.search(r"await fetchWhiteboardState\(\{[^}]*state", body), body
    fetch = _async_body("fetchWhiteboardState")
    assert "await readBoard(url, state)" in fetch, fetch
    assert "await (asked || apiJson(url))" in _async_body("readBoard")


def test_the_open_draws_before_the_board_picker_is_rebuilt() -> None:
    """The picker's list is a third round trip (30 to 100ms) nothing drawn on
    the canvas reads: the open draws and frames, then waits for it."""
    body = _async_body("openWhiteboardBoard")
    assert body.index("wbRestoreOrFrameBoard(") < body.index("await listed.wait"), body
    fetch = _async_body("fetchWhiteboardState")
    assert re.search(r"if \(list\) list\.wait = refreshBoardList\(\)", fetch), fetch
    assert "else await refreshBoardList();" in fetch


def test_the_board_count_is_written_only_to_the_open_boards_row() -> None:
    """With the picker rebuilt after the first render, its selected row is
    still the last board's while that render runs."""
    code = _code("wbSyncBoardCount")
    assert "opt.value !== String(window.currentBoardId)" in code, code


def test_a_prefetched_board_is_used_only_for_the_board_it_was_asked_for() -> None:
    """PR 224 review: a second open during the first one's settle must not draw the first board's answer. Run in node
    with the fetch's helpers stubbed: a prefetch for board 1 handed to a fetch for board 2 asks for board 2 again."""
    import json
    import shutil
    import subprocess

    import pytest

    if not shutil.which("node"):
        pytest.skip("node is not installed")
    fetch = _async_body("fetchWhiteboardState")
    script = (
        "const asked = []; let wbState = null; let writesLanded = 0; const window = { currentBoardId: 2 };\n"
        "const apiJson = async (url) => { asked.push(url); return { board: url }; };\n"
        "const noop = () => {}; const toast = noop; const voiceLine = () => '';\n"
        "const handler = { get: (t, k) => (k in t ? t[k] : noop) };\n"
        "with (new Proxy({ window, apiJson, toast, voiceLine, asked }, handler)) {\n"
        + "async function readBoard("
        + _async_body("readBoard")
        + "\n"
        + "async function fetchWhiteboardState("
        + fetch
        + "\n(async () => {\n"
        "  await fetchWhiteboardState({ state: Promise.resolve({ board: 'one' }), stateFor: 1, list: {} });\n"
        "  const first = wbState;\n"
        "  await fetchWhiteboardState({ state: Promise.resolve({ board: 'two' }), stateFor: 2, list: {} });\n"
        "  console.log(JSON.stringify({ asked, first, second: wbState }));\n"
        "})();\n}\n"
    )
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30, check=True).stdout
    got = json.loads(out)
    assert got["asked"] == ["/whiteboard/?board_id=2"], got
    assert got["first"] == {"board": "/whiteboard/?board_id=2"}, got
    assert got["second"] == {"board": "two"}, got


def test_a_board_read_answered_before_a_write_landed_is_asked_again() -> None:
    """A new board was read twice, and a shape drawn during the second read left the board when that older answer
    came (1 on the server, 0 on screen). Run in node: a write lands while the first answer is on its way."""
    import json
    import shutil
    import subprocess

    import pytest

    if not shutil.which("node"):
        pytest.skip("node is not installed")
    script = (
        "let writesLanded = 0; let asked = 0;\n"
        "const apiJson = async () => { asked += 1; if (asked === 1) writesLanded += 1; return { answer: asked }; };\n"
        "async function readBoard("
        + _async_body("readBoard")
        + "\nreadBoard('/whiteboard/', null).then((got) => console.log(JSON.stringify({ asked, got })));\n"
    )
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30, check=True).stdout
    assert json.loads(out) == {"asked": 2, "got": {"answer": 2}}


def test_the_canvas_reads_nothing_when_a_board_is_being_read_already() -> None:
    """The first look at the canvas asked for the board a second time while New was already reading it."""
    init = _async_body("initWhiteboard")
    assert init.index("if (fetchWhiteboardState.begun) return;") < init.index("await fetchWhiteboardState();")
    assert "fetchWhiteboardState.begun = true;" in _async_body("fetchWhiteboardState")
