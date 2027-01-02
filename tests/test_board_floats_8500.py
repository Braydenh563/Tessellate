"""Source text: the wiring (which bundle carries the file, which act says what is left alone, the Undo's doors) spans
lazy files no harness loads together; the placing and the join themselves run in node.

L-whiteboard-8500: what floats over a board stands in free space, and a map offers to join its loose cards. A map that
held cards but no topic drew its centred "This map has no topics" over them. board-floats.js now finds each floating card
a place nothing is in, and its bar makes the loose cards branches in one press, one Undo.
"""

from __future__ import annotations

import re

from tests._app_js import frontend_text
from tests._objmove_node import JS, needs_node, run

FLOATS = (JS / "board-floats.js").read_text(encoding="utf-8")

#: A window of 1000 by 800 with a card on it at each of `ways`, and a floating card of 300 by 60 to place.
BOARD = """
const box = (left, top, w, h) => ({ left, top, width: w, height: h, right: left + w, bottom: top + h });
const thing = (r) => ({ getBoundingClientRect: () => r, contains: () => false });
globalThis.wbVisibleCanvasRect = () => box(0, 0, 1000, 800);
let ways = [], notices = [];
globalThis.wbInstances = { queryAll: (sel) => (sel.includes("html-layer") ? ways : []) };
document.querySelectorAll = (sel) => (sel === ".toast" ? notices : []);
const card = { dataset: {}, style: {}, offsetParent: thing(box(0, 0, 1000, 800)), contains: () => false,
  getBoundingClientRect: () => box(parseInt(card.style.left) || 0, parseInt(card.style.top) || 0, 300, 60) };
const put = (...rects) => { ways = rects.map((r) => thing(box(...r))); stand(card, FROM_BELOW);
  return [card.style.left, card.style.top].map((v) => parseInt(v)); };
"""


def _run(body: str):
    return run(["board-floats.js"], BOARD + body)


@needs_node
def test_a_floating_card_stands_at_the_foot_and_moves_only_when_something_is_under_it():
    foot, still, moved = _run("__out([put(), put([0, 0, 200, 200]), put([300, 600, 400, 190])]);")
    assert foot == [350, 732]
    assert still == foot, "nothing came under it, so it does not hop"
    assert moved != foot and not (moved[0] < 700 and moved[0] + 300 > 300 and moved[1] < 790 and moved[1] + 60 > 600)


@needs_node
def test_with_no_free_place_it_covers_the_least():
    left, top = _run("__out(put([0, 0, 1000, 700], [0, 700, 600, 100]));")
    assert (left, top) == (692, 732), "only the right end of the foot is clear"


@needs_node
def test_a_notice_costs_a_place_only_when_another_is_as_good():
    away, under = _run("""
    notices = [thing(box(300, 700, 700, 100))];
    const away = put();
    delete card.dataset.stands;
    __out([away, put([0, 0, 1000, 700], [0, 700, 340, 100])]);
    """)
    assert away[0] == 8 or away[1] + 60 <= 700
    assert under == [350, 732], "a notice goes in a moment; what is on the board stays"


def test_the_centred_invitation_is_for_a_map_that_holds_nothing():
    text = frontend_text("whiteboard-map-dialogs.js")
    body = text[text.index("function wbSyncMapEmpty") :][:900]
    for held in ("wbState.objects", "wbState.nodes", "wbState.sketches"):
        assert held in body


#: A map with a centre and what is loose on it; every request the join makes goes in `sent`.
JOIN = """
const sent = [], said = [];
let stuck = 0, gestures = 0, left = [], onPost = () => {};
globalThis.currentBoardId = 3;
globalThis.WB_CARD_DEFAULT_SIZE = { w: 200 };
const centre = { id: 1, kind: "topic", x: 0, y: 0, parent_id: null };
const note = (id, more) => ({ id, entry_id: id * 10, x: 0, y: id, ...more });
const line = (from, to) => ({ id: 90, data: JSON.stringify({ type: "link-curve", sourceId: from, targetId: to, targetKind: "object" }) });
globalThis.wbState = { nodes: [], sketches: [], objects: [centre] };
Object.assign(wbInstances, { outbox: { pending: () => false }, container: () => null });
globalThis.wbMapIndex = () => {
  const nodes = wbState.objects, byId = new Map(nodes.map((n) => [n.id, n])), childrenOf = new Map();
  for (const n of nodes) if (byId.has(n.parent_id)) childrenOf.set(n.parent_id, [...(childrenOf.get(n.parent_id) || []), n]);
  return { nodes, byId, childrenOf, roots: nodes.filter((n) => !byId.has(n.parent_id)) };
};
globalThis.wbMapLeaveLoose = (id, keys) => left.push(...keys);
wbMapLeaveLoose.left = () => new Set(left);
globalThis.wbMapLabel = () => "Trip";
globalThis.wbMapLayout = () => "tidy";
globalThis.wbRecordGesture = async (run) => { gestures += 1; return run(); };
globalThis.apiJson = async (path, { method, body }) => {
  sent.push(method + " " + path);
  const made = { ...JSON.parse(body), id: 100 + sent.length };
  onPost();
  return made;
};
globalThis.wbDeleteNode = async (card) => { if (card.id !== stuck) wbState.nodes = wbState.nodes.filter((n) => n !== card); };
globalThis.wbDeleteObject = async (topic) => { wbState.objects = wbState.objects.filter((o) => o !== topic); };
globalThis.setBusy = () => {};
globalThis.nounCount = (n, word) => n + " " + word;
globalThis.toastAction = (text) => said.push(text);
globalThis.toast = (text) => said.push("bad: " + text);
globalThis.wbRefreshMapState = globalThis.wbMapTidyBranch = async () => {};
globalThis.renderWhiteboardNow = globalThis.selectWbItem = () => {};
bar = { setAttribute: () => {}, removeAttribute: () => {} };
syncBar = () => {};
const cards = () => wbState.nodes.map((n) => n.id);
const branches = () => wbState.objects.filter((o) => o.parent_id === 1).map((o) => o.ref_id ?? o.id);
"""


def _join(body: str):
    return _run(JOIN + "(async () => {" + body + "})();")


@needs_node
def test_one_press_makes_the_loose_cards_branches_in_one_step():
    out = _join("wbState.nodes = [note(2), note(3)]; await joinAll(); __out([cards(), branches(), gestures, said]);")
    assert out == [[], [20, 30], 1, ["Joined 2 card to “Trip”."]]


@needs_node
def test_what_a_topic_could_not_keep_is_not_offered():
    out = _join("""
    wbState.nodes = [note(2), note(3, { locked: true }), note(4, { hidden: true }), note(5, { comments: [{}] }), note(6)];
    wbState.sketches = [line(6, 1)];
    left = ["card:7"]; wbState.nodes.push(note(7));
    wbState.objects.push({ id: 8, kind: "topic", x: 0, y: 0, parent_id: null });
    __out([loose().cards.map((c) => c.id), loose().topics.map((t) => t.id)]);
    """)
    assert out == [[2], [8]]


@needs_node
def test_a_card_that_would_not_go_leaves_no_second_topic():
    out = _join("wbState.nodes = [note(2), note(3), note(4)]; stuck = 3; await joinAll(); __out([cards(), branches(), said]);")
    assert out == [[3, 4], [20], ["Joined 1 card to “Trip”."]]


@needs_node
def test_another_board_waits_for_the_card_in_hand_and_no_more():
    out = _join("""
    wbState.nodes = [note(2), note(3), note(4)];
    let opened = null;
    onPost = () => { opened ??= settle().then(() => cards()); };
    await joinAll();
    __out([await opened, branches(), gestures]);
    """)
    assert out == [[3, 4], [20], 1]
    board = frontend_text("whiteboard.js")
    opening = board[board.index("async function openWhiteboardBoard") :][:700]
    assert "await ensureModule(\"boards\").then(() => window.wbFloats?.settle());" in opening


@needs_node
def test_what_was_put_aside_is_offered_again_when_asked_by_name():
    out = _join("""
    wbState.nodes = [note(2)]; left = ["card:2"];
    wbMapLeaveLoose.none = () => { left = []; };
    let focused = 0; bar.hidden = true;
    globalThis.document = { getElementById: () => ({ focus: () => { focused += 1; } }) };
    const before = loose().cards.length;
    syncBar = () => { bar.hidden = !loose().cards.length; };
    offer();
    wbState.nodes = []; offer();
    __out([before, focused, said]);
    """)
    assert out == [0, 1, ["bad: Everything on this map is joined."]]
    assert "wbFloats.offer()" in frontend_text("whiteboard-commands.js")


def test_one_offer_at_a_time_and_none_that_is_spent():
    offer = frontend_text("whiteboard-map-dialogs.js")
    assert "index.nodes.length !== 1 || wbState.nodes?.length > 0;" in offer, "the templates stood under the join bar"
    text = frontend_text("whiteboard-textedit.js")
    undo = text[text.index("async function wbUndo()") :][:900]
    assert "if (note.toastUndo) dismissToast(note);" in undo


def test_enter_in_a_picker_does_not_reach_the_map_under_it():
    text = frontend_text("pick-row.js")
    enter = text[text.index('event.key === "Enter" && rows[at]') :][:260]
    assert enter.index("stopPropagation") < enter.index("shell.close(")


def test_a_topic_cut_free_by_hand_is_not_offered_back():
    text = frontend_text("whiteboard-map-record.js")
    cut = text[text.index("async function wbMapSeverNow") :][:900]
    assert "wbMapLeaveLoose(boardId, [`topic:${id}`]);" in cut


def test_nothing_of_it_is_fetched_with_the_page():
    lazy = (JS / "lazy-entries.js").read_text(encoding="utf-8")
    assert re.search(r'boardFloats: \[\.\.\.LAZY_MODULES\.boards, "/css/board-floats-lazy\.css", "/js/board-floats\.js"\]', lazy)
    index = (JS.parent / "index.html").read_text(encoding="utf-8")
    assert "board-floats" not in index
