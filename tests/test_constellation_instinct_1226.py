"""Source text: read only to be run, never matched. The larger constellation is worked without being told how.

The owner, 2026-12-26: "it must be seamless and instinctual to use. I should be able to figure it out in 30 seconds".
Each of these was met in the app first: a minimised window that "Larger view" did not bring back, a search that was on
with nothing showing it, a found star on a phone's sky 165px wide, names too faint to read, an empty sky to grow from.
The real files run over the stand-in canvas of test_constellation_live_1222.py.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from tests.test_constellation_larger_1222 import _run
from tests.test_constellation_move_1226 import FRAME, MOVE
from tests.test_constellation_reading_1226 import READ

JS = Path(__file__).resolve().parents[1] / "frontend" / "js"
pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="needs node")

#: Which star each name drawn is of, and how strongly: a sign is a canvas its words were written on.
NAMES = """
const signs = new Map(); const make = document.createElement;
document.createElement = (t) => { const c = make(t); if (t === "canvas") c.getContext = () => (c.ctx ||= Object.assign(pen(), { canvas: c, fillText: (w) => signs.set(c, (signs.get(c) || "") + w) })); return c; };
const drawn = (draw) => { const said = {}; const ctx = Object.assign(pen(), { drawImage(c) { if (signs.has(c)) said[signs.get(c)] = Math.round(ctx.globalAlpha * 100) / 100; } }); draw(ctx); return said; };
const plain2 = { open: [1200, 600], sx: (x) => x, sy: (y) => y, zoom: () => 1, focused: null };
"""


#: The larger sky as it was started, with every star of it, and a button by what it says it does.
BIG = MOVE.replace(
    "const fitted",
    """let seen = null; let whole = null; const opened = dashArtStill.view;
dashArtStill.view = Object.assign((kit) => { const s = kit.startArt; return opened({ ...kit, startArt: (h, v) => (whole = s(h, (seen = v))) }); }, opened);
const by = (title) => all.filter((x) => x.title?.includes?.(title)).at(-1);
const typed = (k) => keys.slice().reverse().forEach((f) => f({ key: k, preventDefault() {}, stopImmediatePropagation() {} }));
const fitted""",
    1,
)


def _node(script: str):
    done = subprocess.run(["node", "-"], input=script, capture_output=True, text=True, timeout=30)
    assert done.returncode == 0, done.stderr[-2000:]
    return json.loads(done.stdout)


def _cut(name: str, start: str, end: str) -> str:
    text = (JS / name).read_text(encoding="utf-8")
    at = text.index(start)
    return text[at : text.index(end, at) + len(end)]


def test_larger_view_brings_back_the_window_that_was_minimised():
    out = _run(
        READ
        + """
globalThis.Event = class { constructor(type) { this.type = type; } }; const heard = [];
const over = Object.assign(node("div"), { className: "sheet-overlay", dispatchEvent: (e) => heard.push(e.type) }); over.append(sheet.card);
const was = sheet; await press("Larger view").run(); out.heard = heard; out.same = sheet === was;
""",
        view=True,
    )
    assert out == {"heard": ["panel-open"], "same": True}


def test_a_minimised_sheet_leaves_escape_and_back_to_the_page():
    """Hidden, it closed on the page's Escape and its pill stayed, over what was opened next."""
    key = _cut("phone-shell.js", "  const onKey = (event) => {\n    if (openSheet.walkRows", "\n  };\n")
    top = _cut("router-overlays.js", "function routerCloseTopOverlay() {", "\n}\n")
    out = _node(
        """
const out = {}; let shut = 0; const card = { contains: () => true }; const modeless = false; const openHelpPopovers = new Set(); const close = () => { shut += 1; };
const openSheet = { walkRows: () => false }; const Node = { DOCUMENT_POSITION_FOLLOWING: 4 };
const overlay = { min: false, classList: { contains: () => false }, matches: () => false, querySelector: () => ({ click: close }), querySelectorAll: () => [] };
const document = { activeElement: null, getElementById: () => null, querySelector: () => null,
  querySelectorAll: (s) => (s.startsWith(".sheet-overlay") && !(overlay.min && s.includes("[data-panel-min]")) ? [overlay] : []) };
const window = globalThis;
"""
        + key
        + top
        + """
const tries = () => { shut = 0; onKey({ key: "Escape", stopPropagation() {} }); const byKey = shut; routerCloseTopOverlay(); return [byKey, shut - byKey]; };
out.up = tries(); overlay.min = true; out.minimised = tries(); process.stdout.write(JSON.stringify(out));
"""
    )
    assert out == {"up": [1, 1], "minimised": [0, 0]}


def test_on_a_phone_a_note_with_a_far_link_is_framed_to_be_read_and_the_link_is_named_at_the_edge():
    out = _run(
        """
const star = (x, y) => ({ x, y, baseX: x, baseY: y }); const { artFrame, artLeaves } = dashArtStill.sky; const home = { k: 1, x: 181, y: 270 };
const read = star(80, 60); const near = [star(100, 90), star(60, 100), star(300, 520)]; const open = [362, 250];
const v = artFrame(home, 362, 540, { star: read, near, open });
const camera = { open, sx: (x) => (x - v.x) * v.k + 181, sy: (y) => (y - v.y) * v.k + 270 };
out.k = v.k; out.at = [read, ...near].map((s) => [camera.sx(s.x), camera.sy(s.y)]); out.leaves = near.map((s) => artLeaves(camera, read, s));
"""
    )
    assert out["k"] >= 1, "no smaller than the sky it was found in"
    for x, y in out["at"][:3]:
        assert 20 < x < 342 and 20 < y < 230, "with its near links in the open, off the edges"
    assert out["leaves"][:2] == [None, None]
    edge = out["leaves"][2]
    assert 0 < edge["x"] < 362 and 0 < edge["y"] < 250 and all(0 < w["y"] < edge["y"] for w in edge["ways"])


def test_on_a_wide_sky_all_it_is_linked_to_is_framed_as_before():
    out = _run(FRAME + "out.far = frame(star(1100, 60), [star(80, 560), star(1150, 300)], [800, 600]);")
    assert all(0 < x < 800 and 0 < y < 600 for x, y in out["far"]["near"])


def test_a_search_that_is_on_looks_on_and_is_cleared_from_anywhere():
    out = _run(
        BIG
        + """
const clear = by("Clear the search"); const on = () => [list.value || "", !clear.hidden]; const c = larger.camera();
out.off = on(); find("work"); document.activeElement = holder; out.away = on(); clear.run(); out.pressed = on();
find("work"); by("Fit the whole sky").run(); out.fit = on();
find("work"); key("ArrowRight"); key("Enter"); escape(); out.read = [...on(), panel.hidden]; escape(); escape(); out.out = [...on(), sheet.open];
""",
        view=True,
    )
    assert out["off"] == ["", False] and out["away"] == ["work", True], "its x is there without the focus"
    assert out["pressed"] == ["", False] and out["fit"] == ["", False]
    assert out["read"] == ["work", True, True], "the note first"
    assert out["out"] == ["", False, True], "then the search, and the sky stays"


def test_a_note_that_is_read_and_all_it_is_linked_to_win_over_the_search():
    out = _run(
        BIG
        + """
const named = dashArtStill.view.named; const c = larger.camera();
const stars = () => whole.artStars(); find("work 2"); list.fire("keydown", { key: "Enter", preventDefault() {} }); run(1500);
const to = one("art-read-list").children.map((li) => li.children[0].children.map((x) => x.textContent || x).join("").trim());
out.linked = to.length; out.read = title(); out.light = stars().filter((s) => c.reads(s)).map((s) => [s.note.title, s.lit > 0.9]);
out.others = stars().filter((s) => !c.reads(s)).every((s) => s.lit < 0.5);
""",
        view=True,
    )
    assert out["read"] == "Work 2" and out["linked"] >= 1
    assert len(out["light"]) == out["linked"] + 1 and all(lit for _, lit in out["light"])
    assert out["others"]


def test_the_names_of_a_read_note_and_its_links_are_drawn_first_while_a_search_is_on():
    out = _run(
        """
fill("Work", 1); await draw(body); const { named } = await (async () => { await enlarge(); return dashArtStill.view; })();
const star = (id, x) => ({ id, x, y: 100, note: { id, title: `n${id}` }, cat: "Work" }); const [a, b, c, d] = [star(1, 100), star(2, 200), star(3, 300), star(4, 400)];
const camera = { sx: (x) => x, sy: (y) => y, focused: null };
const state = { days: { born: () => 1 }, finder: { on: true, hit: (s) => s === a || s === d }, reader: { star: a, near: () => [b, c], leaves: () => null }, pointed: null };
out.names = named({ stars: [a, b, c, d], camera, held: a }, null, state).map(({ star: s, must }) => [s.id, Boolean(must)]);
state.reader = { star: null, near: () => [], leaves: () => null }; out.only = named({ stars: [a, b, c, d], camera, held: null }, null, state).map(({ star: s }) => s.id);
""",
        view=True,
    )
    assert out["names"] == [[1, True], [2, False], [3, False], [4, False]]
    assert out["only"] == [1, 4]


def test_a_name_is_drawn_to_be_read_or_not_at_all():
    out = _run(
        NAMES
        + """
const ink = { dark: true, font: "x", scale: 1, rim: "#000" }; const dot = (title, x, lit) => ({ x, y: 300, note: { id: title, title }, drawSize: 4, halo: 1, lit, vis: 1 });
const stars = [dot("quiet", 200, 0.35), dot("gone", 600, 0.1), dot("full", 900, 1)];
out.names = drawn((ctx) => dashArtStill.sky.artNames(ctx, { stars, clusters: [], camera: plain2, held: null, strength: 1, ink }, stars.map((star) => ({ star, part: 1 }))));
const cat = (name, x) => ({ name, x, y: 200, ry: 40, hue: 200, count: 3, room: 200 }); const lights = { Dim: 0.12, None: 0, All: 1 };
out.labels = drawn((ctx) => dashArtStill.sky.artLabels(ctx, [cat("Dim", 200), cat("None", 500), cat("All", 800)], { view: plain2, strength: 1, lit: (n) => lights[n], ...ink }));
"""
    )
    assert out["names"].pop("full") == 1 and list(out["names"]) == ["quiet"] and out["names"]["quiet"] >= 0.74
    strengths = {name[:3]: alpha for name, alpha in out["labels"].items()}
    assert strengths["All"] == 1 and strengths["Dim"] >= 0.9 and "Non" not in strengths, "measured 4.5:1 and more at these"


def test_a_category_is_not_named_under_the_buttons_on_the_sky():
    out = _run(
        NAMES
        + """
const at = (bars) => { let x = null; const ctx = Object.assign(pen(), { drawImage(c, left) { x = left; } });
  dashArtStill.sky.artLabels(ctx, [{ name: "Health", x: 250, y: 500, ry: 40, hue: 200, count: 9, room: 200 }], { view: { ...plain2, open: [362, 600], bars }, strength: 1, lit: () => 1, dark: true, font: "x", scale: 1, rim: "#000" }); return x; };
out.free = at([]); const zoom = { x: 210, y: 535, w: 150, h: 54 }; out.beside = at([zoom]); out.between = at([zoom, { x: 4, y: 440, w: 180, h: 150 }]);
"""
    )
    assert out["beside"] < out["free"] and out["beside"] > 0
    assert out["between"] < -60, "nor a piece of it between those and the key"


def test_how_many_notes_are_linked_stands_in_the_panel_and_is_the_way_down_to_them():
    out = _run(
        READ
        + """
key("ArrowRight"); key("Enter"); const page = one("art-read-page"); const more = one("art-read-more"); const rows = one("art-read-list");
out.order = page.children.indexOf(more) + 1 === page.children.indexOf(rows); out.says = one("art-read-linked").textContent;
const flags = {}; page.classList.toggle = (name, on) => { flags[name] = on; }; const told = (seen, foot) => { watchers.find((f) => String(f).includes("is-more"))([{ isIntersecting: seen > 0, intersectionRatio: seen, intersectionRect: { bottom: 300 }, boundingClientRect: { bottom: foot } }]); return flags["is-more"]; };
out.more = [told(0, 700), told(0.4, 420), told(1, 300), told(0.5, 300)]; let went = false; rows.scrollIntoView = () => { went = true; }; one("art-read-down").run(); out.went = went;
""",
        view=True,
    )
    assert out["order"] and re.match(r"\d+ linked note", out["says"])
    assert out["more"] == [True, True, False, False], "until the last of them is in view, however long the list"
    assert out["went"]


def test_the_sky_that_grows_has_its_names_and_its_stars_to_come_from_the_first_moment():
    out = _run(
        BIG
        + """
const stars = () => whole.artStars(); press("Watch it grow").run(); run(50); const all2 = stars(); out.names = ["Work", "Home"].map((n) => seen.named(n) > 0.02);
out.there = all2.every((s) => seen.born(s) >= 0.1); out.most = Math.max(...all2.map((s) => seen.born(s))); out.reach = seen.within(all2).length;
run(2500); out.later = all2.filter((s) => seen.born(s) > 0.5).length; run(12000); out.end = [seen.growing(), all2.every((s) => seen.born(s) === 1)];
""",
        view=True,
    )
    assert out["names"] == [True, True] and out["there"]
    assert out["most"] > 0.4, "and the first of them is already coming in"
    assert out["reach"] == 0, "none of them pressed while they move"
    assert out["later"] >= 1 and out["end"] == [False, True]


def test_back_from_a_note_opened_in_the_sky_comes_back_to_the_sky():
    out = _run(
        """
const plainOpen = []; globalThis.openHistoryEntry = { section: async (entry) => plainOpen.push(entry.tab) }; const home = { tab: "dashboard" };
globalThis.tabHistory = { stack: [{ tab: "notes" }, home], index: 1 };
"""
        + BIG
        + """
key("ArrowRight"); key("Enter"); const was = title(); by("Open this note").run(); out.left = !sheet.open;
const gone = sheet; await openHistoryEntry.section({ tab: "notes" }); out.elsewhere = sheet === gone;
await openHistoryEntry.section(home); for (let i = 0; i < 30; i++) await null; out.back = sheet !== gone && sheet.open;
const up2 = sheet; sheet.close(); await openHistoryEntry.section(home); for (let i = 0; i < 30; i++) await null; out.once = sheet === up2; out.tabs = plainOpen;
""",
        view=True,
    )
    assert out["left"] and out["elsewhere"] and out["back"]
    assert out["once"], "closed by hand it stays closed"
    assert out["tabs"] == ["notes", "dashboard", "dashboard"], "the app's own way back still runs"


def test_the_key_says_of_what_and_a_line_is_said_without_a_press():
    out = _run(
        READ
        + """
const words = (li) => (typeof li === "string" ? li : (li.textContent || "") + (li.children || []).map(words).join("")); const board = one("art-key");
out.rows = board.children.map(words); const line = one("art-line-said"); out.line = [words(line), line.hidden];
""",
        view=True,
    )
    said = " / ".join(out["rows"])
    assert "Bigger is a longer note" in said and "Brighter is a newer note" in said and "A line is a link" in said
    assert out["line"] == ["A line is a link", False]


def test_the_apps_search_key_goes_to_find_which_is_one_step_from_the_sky():
    out = _run(
        """
let single = true; Object.assign(globalThis, { shortcuts: { search: { keys: "/" } }, singleKeysOn: () => single, matchesShortcut: (e, keys) => e.key === keys, inEditable: (at) => at?.type === "search" });
"""
        + BIG
        + """
let went = 0; list.select = () => {}; list.focus = () => { went += 1; }; typed("/"); out.sky = went; single = false; typed("/"); out.off = went; single = true;
document.activeElement = list; typed("/"); out.typing = went;
const flat = (x) => [x, ...(x.children || []).flatMap((kid) => (typeof kid === "object" ? flat(kid) : []))]; const order = flat(sheet.card).filter((x) => x.type === "search" || x === holder || x.label);
out.steps = order.indexOf(holder) - order.indexOf(list);
""",
        view=True,
    )
    assert out["sky"] == 1 and out["off"] == 1, "as it does elsewhere, single keys off with the rest"
    assert out["typing"] == 1, "a slash typed is a slash"
    assert out["steps"] == 2, "its own x, hidden while it is empty, and then the sky"


def test_an_offline_notice_can_be_placed_when_there_is_no_server_to_ask():
    """The file that finds a toast its place was asked for with the first toast: offline, it could not come."""
    row = _cut("lazy-entries.js", "  quickNote: [", "]")
    out = _node(f"process.stdout.write(JSON.stringify({{ {row} }}.quickNote));")
    assert "/js/toast-place.js" in out, "in the bundle the app fetches once it is up"
