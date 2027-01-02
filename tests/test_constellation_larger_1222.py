"""Source text: read only to be run, never matched. The constellation says something, and has a larger view.

The owner, 2026-12-22: "can the notebook constellation be improved any further??" A line is a link between two notes,
this week's notes shine, a name is said once, a notebook with one category has the whole sky, and the larger view
(dash-art-view.js) names the stars near the pointer and shows the sky as it was on another day. The real files run
over the stand-in canvas of test_constellation_live_1222.py.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from tests.test_constellation_live_1222 import STAGE

from tessellate.core import names
from tests._app_js import shared_js

JS = Path(__file__).resolve().parents[1] / "frontend" / "js"
pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="needs node")

#: Today is 22 December 2026 in here, whatever day the test runs.
MORE = """
const NOW = Date.parse("2026-12-22T12:00:00"); Date.now = () => NOW;
globalThis.Date = class extends Date { constructor(...a) { a.length ? super(...a) : super(NOW); } static now() { return NOW; } };
globalThis.Path2D = class { moveTo() {} lineTo() {} arc() {} quadraticCurveTo() {} };
let groups = []; let written = [];
fetchDashStats = async () => ({ total_entries: 99, categories: groups });
const DAYS = 86400000; const ago = (d) => new Date(NOW - d * DAYS).toISOString();
//: `n` notes of `cat`, the newest first, `days` between two, as the route answers; `links` are the ids each is linked to.
let id = 0; const fill = (cat, n, { days = 30, links = () => [], count = n } = {}) => {
  const first = id; const made = Array.from({ length: n }, (_, i) => ({ id: first + i, category: cat, title: `${cat} ${i}`, length: 50 + i * 40, created_at: ago(i * days), links: links(i).map((j) => first + j) }));
  id += n; groups.push({ name: cat, count }); written.push(...made); return made;
};
const draw = async (body) => { sky = written; await renderArtWidget(body); return art().artStars(); };
//: The parts of a page the larger view asks for beyond the card's.
globalThis.Option = function (text, value) { return Object.assign(node("option"), { text, value }); };
globalThis.setLabel = (el, label) => { el.label = label; };
globalThis.flashEntry = (n) => { out.opened = n; };
globalThis.showCategoryNotes = (n) => { out.shown = n; };
globalThis.lazyScript = async () => true;
globalThis.ensureModule = async () => {}; globalThis.noteCardBody = (el, entry) => { el.said = entry.content; return Boolean(entry.content); };
globalThis.helpCard = (id, label, sentence, rows) => Object.assign(wired(node("div")), { id, label, sentence, rows });
Object.assign(globalThis, { innerWidth: 1280, innerHeight: 720 });
const keys = [];
globalThis.addEventListener = (type, f) => keys.push(f); globalThis.removeEventListener = (type, f) => keys.splice(keys.indexOf(f), 1);
let sheet = null;
globalThis.openSheet = ({ build, onClose, ...rest }) => {
  const card = wired(node("div")); const part = (name) => Object.assign(wired(node("div")), { className: name, after() {} });
  card.append(part("sheet-head"), part("sheet-title"), part("sheet-close"));
  sheet = { rest, card, open: true, close: () => { sheet.open = false; onClose(); } }; build(card, sheet.close);
};
const press = (label) => all.filter((x) => x.label?.includes(label)).at(-1);
const enlarge = async () => { await press("Larger view").run(); const holder = one("art-holder-large"); Object.assign(holder, { clientWidth: 1200, clientHeight: 600, getBoundingClientRect: () => ({ left: 0, top: 0 }) }); return holder; };
"""


def _run(body: str, view: bool = False, asks: str = ""):
    """`asks` is a route answered with `globalThis.made` rather than the sky's notes."""
    names = ["dash-art-still.js", "dash-art-sky.js", "dash-art-touch.js", "dash-art.js"] + (["dash-art-move.js", "dash-art-read.js", "dash-art-view.js"] if view else [])
    if asks:
        body = f'const plain = apiJson; apiJson = async (path) => (path === "{asks}" ? globalThis.made : plain(path));\n{body}'
    files = shared_js() + "\n".join((JS / name).read_text(encoding="utf-8") for name in names)
    script = f"{STAGE}\n{MORE}\nconst out = {{}};\n{files}\n(async () => {{ const body = node('div');\n{body}\nprocess.stdout.write(JSON.stringify(out)); }})();"
    done = subprocess.run(["node", "-"], input=script, capture_output=True, text=True, timeout=30)
    assert done.returncode == 0, done.stderr[-2000:]
    return json.loads(done.stdout)


def test_a_line_is_a_link_and_a_note_with_none_is_a_dot_alone():
    """A category with few links had a dotted figure through its stars, under a caption that said a line is a link
    (L-ui-modernisation-6400): every line drawn is a link now."""
    out = _run(
        """
fill("Woven", 10, { links: (i) => [(i + 1) % 10, (i + 9) % 10, (i + 5) % 10] }); fill("Loose", 8, { links: (i) => (i === 0 ? [1] : i === 1 ? [0] : []) });
let dashes = 0; const make = document.createElement;
document.createElement = (t) => {
  const el = make(t); const get = el.getContext;
  el.getContext = (...a) => Object.assign(get.call(el, ...a), { setLineDash: () => (dashes += 1) }); return el;
};
const stars = await draw(body); const of = (cat) => stars.filter((s) => s.cat === cat); out.dashes = dashes;
out.true = stars.every((s) => s.links.every((o) => s.note.links.includes(o.note.id)));
out.woven = of("Woven").reduce((n, s) => n + s.links.length, 0);
out.loose = of("Loose").reduce((n, s) => n + s.links.length, 0);
"""
    )
    assert out["true"], "no line joins two notes that are not linked"
    assert out["woven"] == 11, "about one a star, of the fifteen there are"
    assert out["loose"] == 1 and out["dashes"] == 0, "no made-up lines"


def test_threads_across_categories_are_few_and_one_for_any_two():
    out = _run(
        """
for (const cat of ["A", "B", "C", "D", "E", "F", "G", "H"]) fill(cat, 6);
for (const note of written) note.links = written.filter((o) => o.category !== note.category).map((o) => o.id);
const threads = (await draw(body)).flatMap((s) => s.far.map((o) => [s.cat, o.cat].sort().join()));
out.count = threads.length; out.pairs = new Set(threads).size;
"""
    )
    assert out == {"count": 8, "pairs": 8}


def test_this_weeks_notes_are_marked_and_an_import_is_not_all_marks():
    out = _run(
        """
fill("Week", 6, { days: 3 }); fill("Old", 5, { days: 40 });
out.week = (await draw(body)).map((s) => s.fresh).join("");
groups = []; written = []; fill("Imported", 24, { days: 0 }); fill("Other", 3, { days: 0 });
out.many = (await draw(body)).filter((s) => s.fresh).length;
"""
    )
    assert "".join(sorted(out["week"], reverse=True)) == "22110000000", "today, the week's other notes, and nothing older"
    assert out["many"] == 12


def test_one_category_has_the_whole_sky_from_its_oldest_note_to_its_newest():
    out = _run(
        """
fill("Garden", 16, { days: 9 }); const stars = await draw(body); const xs = stars.map((s) => s.baseX);
out.order = xs.every((x, i) => !i || x < xs[i - 1]); out.across = Math.max(...xs) - Math.min(...xs);
"""
    )
    assert out["order"], "the newest is on the right"
    assert out["across"] > 300 * 0.6, "of the 300 the card is drawn at first"


def test_a_name_is_said_once_and_the_row_under_the_sky_is_what_it_could_not_say():
    out = _run(
        """
globalThis.observeSize = Object.assign((el, job) => (globalThis.sized = job), { stop() {} });
const names = () => one("art-legend").children.map((c) => c.dataset?.category || c.label);
fill("Work", 4); fill("Home", 4); await draw(body); sized.write({ width: 900 }); out.none = names();
for (const cat of ["Ab", "Bc", "Cd", "De", "Ef", "Fg", "Past one", "Past two"]) fill(cat, 3);
await draw(body); sized.write({ width: 900 }); out.past = names();
one("art-legend").children[0].run(); out.goes = out.shown;
groups[0].name = "A name with no hope at all of fitting under a cluster in this sky"; await draw(body); sized.write({ width: 500 }); out.cut = names().length; out.first = names()[0] === groups[0].name;
"""
    )
    assert out["none"] == [], "every name is in the sky"
    assert out["past"] == ["Past one", "Past two"] and out["goes"] == "Past one", "a category the sky has no room for opens its notes"
    assert out["cut"] == 3 and out["first"]


def test_space_looks_closer_and_comes_back_without_the_pointer():
    out = _run(
        """
fill("Work", 4); fill("Home", 4); await draw(body);
const seen = []; const holder = one("art-holder"); const key = (k) => holder.fire("keydown", { key: k, preventDefault() {}, stopPropagation() {}, stopImmediatePropagation() {} });
key("ArrowRight"); key(" "); seen.push(art().focused()); key(" "); seen.push(art().focused()); out.seen = seen; out.first = art().artStars()[0].cat;
"""
    )
    assert out["seen"] == [out["first"], None]


def test_save_png_is_wide_enough_to_print():
    out = _run(
        """
fill("Work", 4); fill("Home", 4); await draw(body);
const real = document.createElement; let widest = null;
document.createElement = (t) => { const el = real(t); if (t === "canvas") { el.toBlob = () => { widest = [el.width, el.height]; }; } return el; };
press("Save PNG").run(); out.size = widest;
"""
    )
    assert out["size"][0] >= 3000
    assert abs(out["size"][0] / out["size"][1] - 300 / 280) < 0.01, "the sky's own shape"


def test_the_larger_view_has_a_route_to_every_star_and_category_that_is_not_the_pointer():
    out = _run(
        """
fill("Work", 6); fill("Home", 6); await draw(body);
await enlarge();
const holderKey = (k) => one("art-holder-large").fire("keydown", { key: k, preventDefault() {}, stopPropagation() {} });
out.sheet = [sheet.rest.variant, sheet.rest.label];
const list = sheet.card.children.at(-1).children.map((li) => li.children[0].textContent); out.listed = list.length; out.hasNames = list[0].startsWith("Work 0, Work, ");
out.select = all.some((x) => x.tag === "select"); const head = sheet.card.children.find((x) => x.className === "sheet-head").children.find((x) => x.className === "dialog-head-actions");
out.menu = head.children[0].children.map((a) => a.label);
const place = one("art-place"); out.far = place.hidden; holderKey(" "); out.near = place.hidden; out.named = one("art-place-name").children.at(-1).textContent ?? one("art-place-name").textContent;
out.over = one("art-stage").children.includes(place); out.ways = place.children[0].children.map((x) => x.label).filter(Boolean); run(900); place.children[0].children[0].run(); out.back = place.hidden;
""",
        view=True,
    )
    assert out["sheet"] == ["panel", "Notebook constellation"]
    assert out["listed"] == 12 and out["hasNames"], "every star has a route that is not the canvas"
    #: The select went with its bar (L-ui-modernisation-6401): the ways in are a press on the name, Space on a star, and the find field.
    assert out["select"] is False
    assert [names.fill(label) for label in out["menu"]] == ["ph:dice-five Rearrange", "ph:floppy-disk Save PNG"]
    assert out["far"] is True and out["near"] is False, "a category looked at has the way to its notes"
    assert out["over"], "over the sky, so its coming does not change the sky's height"
    #: The way out to the notes stood alone over the sky, with no way back beside it (L-ui-modernisation-8505).
    assert [way.split(" ", 1)[1] for way in out["ways"]] == ["Whole sky", "Show in Notes"] and out["back"] is True


DAYS = """
let told = 0; const stars = [0, 1, 5, 20, 60].map((d) => ({ note: { created_at: ago(d) }, fresh: d < 7 ? 1 : 0 })).concat({ note: null, fresh: 0 });
const days = dashArtStill.view.days(stars, () => { told += 1; });
const there = () => stars.map((s) => Math.round(days.born(s))).join("");
"""


def test_the_sky_on_another_day_is_the_notes_there_were_then():
    out = _run(
        DAYS
        + """
out.today = there(); days.go(0); out.first = there(); days.go(days.last - 10); out.then = there(); days.shine(stars); out.shone = stars[3].fresh;
days.go(days.last); days.shine(stars); out.back = there(); out.fresh = stars.map((s) => s.fresh).join(""); out.last = days.last;
""",
        view=True,
    )
    assert out["last"] == 60
    assert out["today"] == out["back"] == "111111"
    assert out["first"] == "000010"
    assert out["then"] == "000110", "a note whose day is not known is in today's sky only"
    assert out["shone"] == 0 and out["fresh"] == "111000", "and today's week shines again"


def test_the_sky_grows_only_when_asked_and_ends_at_today():
    out = _run(
        DAYS
        + """
out.still = days.tick() || told; days.play(); clock += 4000; days.tick(); out.half = there(); out.moving = days.playing;
clock += 9000; out.goes = days.tick(); out.end = [there(), days.at];
""",
        view=True,
    )
    assert out["still"] == 0
    assert out["half"] == "000010" and out["moving"]
    assert out["goes"] is False and out["end"] == ["111111", None]


def test_entering_the_only_category_keeps_all_of_its_months_in_the_picture():
    out = _run(
        """
fill("Garden", 16, { days: 9 }); const stars = await draw(body); run(400);
const drawn = []; const pen = one("art-holder").children.find((c) => c.tag === "canvas").getContext("2d");
pen.scale = (k) => drawn.push(k); art().focus("Garden"); run(2000); out.k = Math.max(...drawn);
"""
    )
    assert out["k"] == 1


#: The larger view with its slider in hand: notes from today back to sixty days ago.
UP = """
fill("Work", 5, { days: 15, links: (i) => [(i + 1) % 5] }); fill("Home", 1); await draw(body); let big = null;
const make = document.createElement; document.createElement = (t) => { const el = make(t); if (t === "div") Object.assign(el, { clientWidth: 1200, clientHeight: 600 }); return el; };
await enlarge(); const holder = one("art-holder-large"); const range = all.filter((x) => x.type === "range").at(-1);
const slide = (day) => { range.value = day; range.fire("input"); };
const key = (k) => holder.fire("keydown", { key: k, preventDefault() {}, stopPropagation() {}, stopImmediatePropagation() {} });
"""


def test_a_note_not_written_yet_on_that_day_cannot_be_pointed_at_or_opened():
    out = _run(
        UP
        + """
slide(0); key("ArrowRight"); key("Enter"); out.read = one("art-read-title").textContent; key("Enter"); out.first = out.opened; out.shut = !sheet.open;
""",
        view=True,
    )
    #: Enter reads the star over the sky and, on the one being read, opens it (L-ui-modernisation-6600).
    assert out == {"first": 4, "opened": 4, "read": "Work 4", "shut": True}, "the only note there was, the oldest"


def test_a_star_in_hand_is_let_go_when_the_sky_goes_back_before_it_or_grows():
    out = _run(
        UP
        + """
const tip = () => /is-on/.test(one("art-tip").className) ; const on = []; one("art-tip").classList.toggle = (c, v) => on.push(v);
key("ArrowRight"); slide(0); out.back = on.join(); on.length = 0;
slide(60); key("ArrowRight"); press("Watch it grow").run(); out.grows = on.join();
const said = () => all.filter((x) => /art-time-said/.test(x.className)).at(-1).textContent; const was = said(); run(3000); out.moves = said() !== was;
key("ArrowRight"); out.none = on.length;
""",
        view=True,
    )
    assert out == {"back": "true,false", "grows": "true,false", "moves": True, "none": 2}


def test_a_day_is_the_day_the_slider_says_across_a_clock_change(monkeypatch):
    monkeypatch.setenv("TZ", "Europe/London")
    out = _run(DAYS.replace("20, 60]", "20, 80]") + "out.days = []; for (let d = 0; d < days.last; d++) { days.go(d); out.days.push(days.day()); }", view=True)
    assert out["days"] == list(range(80))


def test_a_sky_laid_out_again_on_a_past_day_keeps_that_weeks_shine():
    out = _run(
        UP.replace("await enlarge();", "observeSize = Object.assign((el, job) => { big = job; }, { stop() {} }); globalThis.observeSize = observeSize; await enlarge();")
        + """
let seen = null; slide(1);
const real = Array.prototype.concat; Array.prototype.concat = function (...a) { if (a[0]?.[0]?.baseX !== undefined) seen = a[0]; return real.apply(this, a); };
big.write({ width: 1000, height: 500 }); out.shine = seen.filter((s) => s.cat === "Work").map((s) => s.fresh).join("");
""",
        view=True,
    )
    assert out["shine"].endswith("1") and out["shine"][0] != "2", "the week it is showing, not this one"


def test_the_larger_view_does_not_move_the_cards_clock():
    out = _run(
        UP
        + """
run(12000); const was = art().artStars().map((s) => s.x); out.rests = Boolean(art().rested);
holder.fire("focusin"); run(12000); clock += 60000; sheet.close();
all.find((x) => x.className === "art-holder").fire("focusin"); run(17); out.jump = Math.max(...art().artStars().map((s, i) => Math.abs(s.x - was[i]))) > 0.2;
""",
        view=True,
    )
    assert out == {"rests": True, "jump": False}


def test_the_name_card_is_over_the_larger_sky_not_under_it():
    css = (JS.parent / "css" / "dash-art-lazy.css").read_text(encoding="utf-8")
    assert ".art-view > .art-holder > canvas" not in css, "a positioned canvas, added after the card, is painted over it"


def test_the_name_card_stands_where_it_hides_the_fewest_stars_and_inside_the_sky():
    out = _run(
        """
const at = { x: 180, y: 160, width: 360, height: 320 };
const cover = dashArtStill.tipAt;
out.alone = cover(at, 160, 60, []);
out.above = cover(at, 160, 60, [{ x: 150, y: 110 }, { x: 200, y: 120 }]);
out.corner = cover({ ...at, x: 4, y: 4 }, 160, 60, []);
out.short = cover({ x: 60, y: 30, width: 120, height: 60 }, 110, 58, []);
"""
    )
    assert out["alone"] == [100, 86], "above its star when nothing is hidden there"
    assert out["above"] == [100, 174], "under it when stars stand above"
    assert out["corner"][0] >= 6 and out["corner"][1] >= 6
    assert out["short"][0] >= 6 and out["short"][1] >= 6


def test_a_note_with_no_links_is_read_among_the_names_of_its_category():
    out = _run(
        """
const star = (name, cat) => ({ note: { title: name, created_at: ago(1) }, cat, near: [], size: 1, x: 1, y: 1, fresh: 0 });
const stars = [star("a", "Home"), star("b", "Home"), star("c", "Work")];
const sky = { stars, camera: { sx: (x) => x, sy: (y) => y, zoom: () => 2, open: [100, 100] }, held: null };
const state = { days: { at: null, born: () => 1 }, finder: { on: false }, reader: { star: stars[0], near: () => [] } };
out.named = dashArtStill.view.named(sky, null, state).map(({ star: s }) => s.note.title);
""",
        view=True,
    )
    assert out["named"] == ["a", "b"], "its own category is named round it, the rest of the sky is quiet"
