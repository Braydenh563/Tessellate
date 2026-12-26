"""Source text: read only to be run, never matched. The larger constellation framed, moved and followed by hand.

L-ui-modernisation-8505, the owner: "a little awkward to use and interact with ux wise". A picked star sat off centre
with a link off the foot, nothing zoomed or came back, and a linked note was a way in with no way out. The real files
run over the stand-in canvas of test_constellation_live_1222.py.
"""

from __future__ import annotations

import shutil

import pytest

from tests.test_constellation_larger_1222 import _run
from tests.test_constellation_reading_1226 import READ

pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="needs node")

MOVE = (
    'const fitted = dashArtStill.move; let larger = null; dashArtStill.move = (h, s) => fitted(h, (larger = s));\n'
    + READ
    + """
globalThis.zoomWheelDelta = (e) => -e.deltaY / 100;
const pointer = (type, id, x, y, at = 0, more = {}) => { const e = { pointerId: id, pointerType: "mouse", button: 0, buttons: 1, clientX: x, clientY: y, timeStamp: at,
  preventDefault() {}, stopImmediatePropagation() { e.stopped = true; }, ...more }; holder.fire(type, e); return e; };
"""
)

FRAME = """
const home = { k: 1, x: 600, y: 300 }; const star = (x, y) => ({ baseX: x, baseY: y });
const at = (v, s) => [(s.baseX - v.x) * v.k + 600, (s.baseY - v.y) * v.k + 300].map(Math.round);
const frame = (s, near, open) => { const v = dashArtStill.sky.artFrame(home, 1200, 600, { star: s, near, open }); return { k: v.k, star: at(v, s), near: near.map((o) => at(v, o)) }; };
"""


def test_a_read_star_and_every_note_it_is_linked_to_stand_in_the_open_part():
    out = _run(
        FRAME
        + """
out.close = frame(star(1000, 500), [star(1050, 540), star(980, 590)], [800, 600]);
out.far = frame(star(1100, 60), [star(80, 560), star(1150, 300)], [800, 600]);
out.phone = frame(star(300, 500), [star(900, 100)], [1200, 260]);
"""
    )
    for case, (wide, high) in {"close": (800, 600), "far": (800, 600), "phone": (1200, 260)}.items():
        for x, y in [out[case]["star"], *out[case]["near"]]:
            assert 0 < x < wide and 0 < y < high, (case, x, y)
    x, y = out["close"]["star"]
    assert out["close"]["k"] == 2 and abs(x - 400) <= 134 and abs(y - 300) <= 101, "in the middle third"
    assert out["far"]["k"] < 1, "as far out as it takes"


def test_a_star_alone_is_in_the_middle_third_wherever_in_the_sky_it_is():
    out = _run(FRAME + "out.at = [[20, 20], [600, 300], [1190, 590]].map(([x, y]) => frame(star(x, y), [], [700, 600]).star);")
    for x, y in out["at"]:
        assert abs(x - 350) <= 117 and abs(y - 300) <= 101


def test_the_sky_is_dragged_zoomed_and_put_back_and_a_drag_opens_nothing():
    out = _run(
        MOVE
        + """
const c = larger.camera(); const where = () => [c.sx(0), c.sy(0), c.zoom()].map((v) => Math.round(v * 100) / 100);
out.home = where();
pointer("pointerdown", 1, 300, 300); pointer("pointermove", 1, 302, 301, 10); out.wobble = where();
pointer("pointermove", 1, 400, 340, 30); pointer("pointerup", 1, 400, 340, 400); out.dragged = where();
const click = pointer("click", 1, 400, 340, 401); out.swallowed = Boolean(click.stopped);
pointer("pointerdown", 1, 5, 5, 500); out.next = Boolean(pointer("click", 1, 5, 5, 501).stopped); pointer("pointerup", 1, 5, 5, 502);
key("0"); run(1500); out.back = where();
const under = (x) => (x - c.sx(0)) / c.zoom(); const was = under(200);
holder.fire("wheel", { deltaY: -100, clientX: 200, clientY: 100, preventDefault() {} }); run(1500); out.zoom = c.zoom(); out.kept = [was, under(200)];
for (let i = 0; i < 30; i++) key("+"); run(3000); out.most = c.zoom(); key("0"); run(1500);
const touch = { pointerType: "touch" };
pointer("pointerdown", 1, 500, 300, 0, touch); pointer("pointerdown", 2, 600, 300, 0, touch);
pointer("pointermove", 1, 450, 300, 10, touch); pointer("pointermove", 2, 650, 300, 20, touch); out.pinched = c.zoom();
""",
        view=True,
    )
    assert out["wobble"] == out["home"], "a press that shakes is a press"
    assert out["dragged"][:2] == [out["home"][0] + 100, out["home"][1] + 40]
    assert out["swallowed"] and not out["next"]
    assert out["back"] == out["home"]
    assert out["zoom"] == pytest.approx(2, abs=0.02) and out["kept"][1] == pytest.approx(out["kept"][0], abs=1.5), "about the pointer"
    assert out["most"] == pytest.approx(5, abs=0.02)
    assert out["pinched"] == pytest.approx(2, abs=0.05), "two fingers twice as far apart"


def test_a_linked_note_followed_has_a_way_back_and_the_foot_says_what_the_arrows_go_through():
    out = _run(
        READ
        + """
const which = () => one("art-read-which").textContent; const back = one("art-read-back"); const links = () => one("art-read-list").children.map((li) => li.children[0]);
find("work 2"); list.fire("keydown", { key: "Enter", preventDefault() {} }); out.found = which(); find(""); out.of = which(); out.first = [title(), back.hidden];
out.says = one("art-read-linked").textContent.startsWith(`${links().length} linked`); const to = links()[0]; to.fire("click"); to.run?.(); out.followed = [title(), back.hidden];
back.run(); out.returned = [title(), back.hidden];
""",
        view=True,
    )
    assert out["found"] == "1 of 1 found" and out["of"].endswith(" of 5 in Work")
    assert out["says"]
    assert out["first"] == ["Work 2", True] and out["followed"][0] != "Work 2" and out["followed"][1] is False
    assert out["returned"] == ["Work 2", True]


def test_the_key_waits_behind_its_button_and_escape_closes_it_before_the_note():
    out = _run(
        READ
        + """
const board = one("art-key"); const at = () => [!board.hidden, !panel.hidden]; key("ArrowRight"); key("Enter"); out.steps = [at()];
press("Key").run(); out.steps.push(at()); escape(); out.steps.push(at()); escape(); out.steps.push(at());
""",
        view=True,
    )
    assert out["steps"] == [[False, True], [True, True], [False, True], [False, False]]


def test_a_note_with_only_a_picture_is_not_called_a_title():
    out = _run(
        READ
        + """
const words = () => { const box = one("art-read-words"); return box.children.map((x) => x.textContent).join(); };
let holds = true; globalThis.noteCardBody = (host) => { host.replaceChildren(); return holds; }; const plain = apiJson; apiJson = async (p) => (p.startsWith("/entries/") ? { content: "" } : plain(p));
const wait = async () => { for (let i = 0; i < 9; i++) await null; };
key("ArrowRight"); key("Enter"); await wait(); out.sketch = words(); holds = false; key("ArrowRight"); await wait(); out.bare = words();
""",
        view=True,
    )
    assert out == {"sketch": "", "bare": "Only a title so far."}


def test_a_picture_opened_over_the_sky_has_its_own_escape():
    out = _run(
        READ
        + """
key("ArrowRight"); key("Enter"); const lightbox = document.createElement("div"); document.activeElement = lightbox;
let taken = false; const press2 = (k) => keys.slice().reverse().forEach((f) => f({ key: k, code: "Equal", ctrlKey: k === "=", preventDefault() { taken = true; }, stopImmediatePropagation() {} }));
press2("Escape"); press2("="); out.left = [taken, !panel.hidden]; document.activeElement = holder; press2("Escape"); out.then = [taken, !panel.hidden];
""",
        view=True,
    )
    assert out == {"left": [False, True], "then": [True, False]}


def test_all_the_way_out_the_sky_is_in_the_middle_wherever_it_was_zoomed():
    out = _run(
        MOVE
        + """
const c = larger.camera(); const wheel = (dy, x, y, n) => { for (let i = 0; i < n; i++) holder.fire("wheel", { deltaY: dy, clientX: x, clientY: y, preventDefault() {} }); run(1500); };
const where = () => [c.sx(0), c.sy(0), c.zoom()].map(Math.round); out.home = where();
wheel(-100, 30, 40, 10); wheel(100, holder.clientWidth - 5, holder.clientHeight - 5, 20); out.out = where();
""",
        view=True,
    )
    assert out["out"] == out["home"]


def test_a_note_beside_a_search_that_misses_it_is_still_counted_in_its_category():
    out = _run(
        READ
        + """
key("ArrowRight"); key("Enter"); const which = one("art-read-which"); out.before = which.textContent;
find("zzz"); out.missed = which.textContent; const none = one("art-none"); out.none = !none.hidden && none.children[0].textContent;
""",
        view=True,
    )
    assert out["missed"] == out["before"] and not out["before"].startswith("0")
    assert out["none"] == "No star here has that name."
