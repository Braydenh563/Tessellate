"""Source text: read only to be run, never matched. The constellation's sketch: the real files over a stand-in canvas and a clock the test turns.

Review of 2026-12-22, each reproduced in the app first: a switch that asks for stillness turned on while the sky
drifted did nothing until the card was drawn again; a theme change dropped the category being looked at but left its
button down; it drew under the settling cards, unseen; and every frame outlined every name (222 of its 402 ms).
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from tests._app_js import shared_js

JS = Path(__file__).resolve().parents[1] / "frontend" / "js"
pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="needs node")

STAGE = """
let clock = 1000; let frames = []; let filling = false; let still = false; let outlined = 0; let painted = 0;
//: The observer reports once to whoever starts to watch, as the browser's does: the sky is built from that width.
let wide = 300;
const watchers = [];
globalThis.performance = { now: () => clock };
globalThis.requestAnimationFrame = (f) => frames.push(f);
globalThis.cancelAnimationFrame = () => {};
globalThis.Path2D = class { moveTo() {} lineTo() {} arc() {} };
globalThis.IntersectionObserver = class { constructor(f) { watchers.push(f); } observe() {} disconnect() {} };
const pen = () => new Proxy({}, { get: (o, k) => k in o ? o[k] : k === "measureText" ? (w) => ({ width: w.length * 7 })
  : k.startsWith?.("create") ? () => ({ addColorStop() {} }) : k === "strokeText" ? () => { outlined += 1; } : () => {}, set: (o, k, v) => { o[k] = v; return true; } });
const all = [];
const node = (tag) => {
  const on = {};
  const el = { tag, children: [], dataset: {}, style: {}, attributes: {}, isConnected: true, textContent: "",
    classList: { add() {}, remove() {}, toggle() {} }, getContext: () => (el.ctx ||= Object.assign(pen(), { canvas: el })),
    setAttribute: (k, v) => { el.attributes[k] = v; }, getAttribute: (k) => el.attributes[k] ?? null, removeAttribute() {}, focus() {}, contains: () => false,
    remove() { const gone = (x) => { all.splice(all.indexOf(x), all.includes(x) ? 1 : 0); x.children?.forEach(gone); }; gone(el); },
    append: (...kids) => { for (const kid of kids) { if (kid && typeof kid === "object") kid.parentElement = el; el.children.push(kid); } },
    appendChild: (kid) => el.append(kid), replaceChildren: (...kids) => { el.children = []; el.append(...kids); },
    addEventListener: (type, f) => { (on[type] ||= []).push(f); }, removeEventListener() {}, fire: (type, event = {}) => (on[type] || []).forEach((f) => f(event)),
    closest: (s) => {
      if (s === ".dash-filling") return filling ? el : null;
      const names = s.split(", ").map((name) => name.slice(1));
      let up = el; while (up && !names.some((name) => String(up.className || "").split(" ").includes(name))) up = up.parentElement;
      return up || null;
    }, querySelector: (s) => el.querySelectorAll(s)[0] || null,
    querySelectorAll: (s) => { const names = [...s.matchAll(/\\.([\\w-]+)/g)].map((m) => m[1]); return all.filter((x) => String(x.className || "").split(" ").some((c) => names.includes(c))); } };
  all.push(el);
  return el;
};
const wired = (el) => { const add = el.classList; add.add = (c) => { el.className = `${el.className || ""} ${c}`; }; return el; };
const modals = [];
globalThis.document = { createElement: (t) => wired(node(t)), createTextNode: (t) => t,
  getElementsByClassName: () => modals, querySelector: () => null, body: {}, documentElement: { dataset: {} },
  fonts: { status: "loaded" } };
globalThis.window = globalThis; globalThis.matchMedia = () => ({ matches: false });
globalThis.getComputedStyle = () => ({ fontFamily: "x", getPropertyValue: () => "#fff" });
Object.assign(globalThis, { reducedMotionWanted: () => still, emblemHsl: () => [230, 0.8, 0.6], batteryModeOn: () => false, Power: { allows: () => true }, resolvedTheme: () => "dark", refreshArtForTheme: { faces: { changes: 0 } }, currentAccentHex: () => "#336699",
  categoryDotColour: () => "#884422", categoryMark: () => wired(node("i")),
  observeSize: Object.assign((el, job) => {
    globalThis.sized = () => job.write(job.read([{ contentRect: { width: wide, height: 280 } }]));
    Promise.resolve().then(sized);
  }, { stop() {} }),
  afterFrames: (f) => f(), nounCount: (n, w) => `${n} ${w}s`, dashEmpty() {}, setTimeout: () => 0,
  smallButton: (label, title, run) => Object.assign(wired(node("button")), { label, title, run }),
  //: The rows of the ⋯ are found by their labels, as a button is.
  kebabMenu: (rows) => { const menu = node("span"); menu.append(...rows.map((row) => Object.assign(wired(node("button")), row))); return menu; } });
let sky = [{ id: 1, category: "Work", title: "a", length: 40, created_at: "2026-12-01" }, { id: 2, category: "Work", title: "b", length: 90, created_at: "2026-12-01" }, { id: 3, category: "Home", title: "c", length: 60, created_at: "2026-12-01" }];
let fetchDashStats = async () => ({ total_entries: 3, categories: [{ name: "Work", count: 2 }, { name: "Home", count: 1 }] });
let shared = []; let apiJson = async (path) => { if (!sky) throw new Error("refused"); return path === "/insights/sky/between" ? shared : sky; };
Object.assign(globalThis, { fetchDashStats, apiJson });
//: `ms` of frames at sixty a second.
const run = (ms) => { for (const end = clock + ms; clock < end; ) { clock += 1000 / 60; const due = frames; frames = []; for (const f of due) f(clock); } };
const at = () => art().artStars().map((s) => [s.x, s.y].map((v) => v.toFixed(4)).join()).join(" ");
const art = () => renderArtWidget.sweep.artInstance;
const moves = (ms = 500) => { const was = at(); run(ms); return at() !== was; };
const one = (name) => all.filter((x) => String(x.className || "").split(" ").includes(name)).at(-1);
"""


def _run(body: str):
    files = shared_js() + "\n".join((JS / name).read_text(encoding="utf-8") for name in ("dash-art-still.js", "dash-art-sky.js", "dash-art-touch.js", "dash-art.js"))
    script = f"{STAGE}\n{files}\n(async () => {{ const body = node('div'); const out = {{}};\n{body}\nprocess.stdout.write(JSON.stringify(out)); }})();"
    done = subprocess.run(["node", "-"], input=script, capture_output=True, text=True, timeout=30)
    assert done.returncode == 0, done.stderr[-2000:]
    return json.loads(done.stdout)


def test_a_switch_for_stillness_stops_the_sky_that_is_up_and_off_lets_it_go_on():
    out = _run(
        """
await renderArtWidget(body); const holder = one("art-holder");
holder.fire("focusin"); out.drifts = moves();
still = true; run(100); out.stilled = !moves();
holder.fire("focusin"); out.staysStill = !moves(); out.idle = frames.length;
const was = art().artStars().map((s) => s.x); clock += 60000; still = false; holder.fire("focusin"); run(50);
out.fromWhereItStood = art().artStars().every((s, i) => Math.abs(s.x - was[i]) < 0.2); out.again = moves();
"""
    )
    assert out == {"drifts": True, "stilled": True, "staysStill": True, "idle": 0, "fromWhereItStood": True, "again": True}


def test_a_card_gone_and_back_between_two_reports_is_not_left_hidden():
    """A busy page hears both at once. The first of them was the one read, so a card in plain sight answered neither
    the pointer nor Regenerate (2 of 12 loads of the dashboard at 4x) until it was scrolled away and back."""
    out = _run(
        """
await renderArtWidget(body); run(3000); watchers.at(-1)([{ isIntersecting: false }, { isIntersecting: true }]);
one("art-holder").fire("focusin"); out.drifts = moves();
watchers.at(-1)([{ isIntersecting: true }, { isIntersecting: false }]); out.hidden = !moves();
"""
    )
    assert out == {"drifts": True, "hidden": True}


def test_the_sky_rests_under_an_open_modal_and_only_there():
    out = _run(
        """
const modal = (open, over) => ({ classList: { contains: () => !open }, contains: () => over });
await renderArtWidget(body); const holder = one("art-holder");
modals.push(modal(false, false)); holder.fire("focusin"); out.shut = moves();
modals.push(modal(true, false)); out.behind = !moves(); modals.pop();
modals.push(modal(true, true)); holder.fire("focusin"); out.inside = moves();
"""
    )
    assert out == {"shut": True, "behind": True, "inside": True}


def test_with_less_motion_a_category_and_a_regenerate_change_the_picture_and_rest():
    out = _run(
        """
still = true; await renderArtWidget(body); out.idle = frames.length;
art().focus("Work"); out.focused = art().focused(); run(400); out.rests = frames.length;
const was = at(); all.find((x) => /name:rearrange/.test(x.label)).run(); run(400); out.changed = at() !== was; out.restsAgain = frames.length;
"""
    )
    assert out == {"idle": 0, "focused": "Work", "rests": 0, "changed": True, "restsAgain": 0}


def test_a_theme_change_keeps_the_category_in_view_and_the_stars_where_they_are():
    out = _run(
        """
await renderArtWidget(body); run(3000); art().focus("Work"); run(12000);
const was = art().artStars().map((s) => s.x); const before = art(); clock += 5000; refreshArtForTheme.faces.changes += 1; dashArtRefresh();
out.rebuilt = art() !== before; out.focused = art().focused(); out.same = art().artStars().every((s, i) => Math.abs(s.x - was[i]) < 0.05);
await renderArtWidget(body); out.fresh = art().focused();
"""
    )
    assert out == {"rebuilt": True, "focused": "Work", "same": True, "fresh": None}


def test_a_look_changed_from_another_page_draws_the_sky_once_when_the_dashboard_is_back():
    """L-general-4818: each look tried in Settings over Notes built the hidden dashboard's sky, a font twice."""
    out = _run(
        """
await renderArtWidget(body); run(3000); const holder = one("art-holder"); let away = true;
const near = holder.closest; holder.closest = (s) => (s === ".tab-page.hidden" ? (away ? holder : null) : near(s));
const before = art(), had = watchers.length; refreshArtForTheme.faces.changes += 1; dashArtRefresh(); dashArtRefresh(); dashArtRefresh();
out.kept = art() === before; out.waits = watchers.length - had;
const seen = watchers[had]; seen([{ isIntersecting: false }]); seen([{ isIntersecting: true }]); out.stillKept = art() === before;
away = false; seen([{ isIntersecting: true }]); out.drawn = art() !== before;
"""
    )
    assert out == {"kept": True, "waits": 1, "stillKept": True, "drawn": True}


def test_several_settings_changed_at_once_build_the_sky_once():
    source = (JS / "dashboard-widgets.js").read_text(encoding="utf-8")
    told = source[source.index("function refreshArtForTheme() {") : source.index("refreshArtForTheme.faces = {")]
    script = f"""let frame = [], drawn = 0, graph = 0; const afterFrames = (f) => frame.push(f);
const window = {{ dashArtRefresh: () => drawn++, gcThemeChanged: () => graph++ }};
{told}
refreshArtForTheme(); refreshArtForTheme(); const early = drawn; frame.splice(0).forEach((f) => f());
refreshArtForTheme(); frame.splice(0).forEach((f) => f()); process.stdout.write(JSON.stringify([early, drawn, graph]));"""
    done = subprocess.run(["node", "-"], input=script, capture_output=True, text=True, timeout=30)
    assert json.loads(done.stdout or "null") == [0, 2, 3], done.stderr


def test_nothing_is_drawn_while_the_cards_settle_and_the_glimpse_follows():
    out = _run(
        """
filling = true; await renderArtWidget(body); out.unseen = !moves(2500);
filling = false; out.glimpse = moves(500); run(2500); out.rests = !moves();
"""
    )
    assert out == {"unseen": True, "glimpse": True, "rests": True}


def test_a_name_is_outlined_once_not_every_frame():
    out = _run("await renderArtWidget(body); run(1400); out.outlined = outlined; art().focus('Work'); run(900); out.after = outlined;")
    assert out["outlined"] == 5, "once for each of the two categories and, in a sky this new, its three notes"
    assert out["after"] == 5, "a category looked at draws the same pictures again"


def test_names_that_did_not_come_offer_retry_and_private_notes_are_not_a_failure():
    out = _run(
        """
const real = sky; sky = null; await renderArtWidget(body);
const said = () => one("art-caption").textContent || one("art-caption").children.filter((c) => typeof c === "string").join("");
const retry = () => one("art-caption").children.find((c) => c.run);
out.failed = said(); out.retry = retry()?.label;
sky = real; await retry().run(); out.after = said(); out.named = art().artStars().some((s) => s.note);
sky = []; await renderArtWidget(body); out.sealed = said(); out.noRetry = !retry();
"""
    )
    assert out["failed"] == "The notes behind the stars didn't load." and "Try again" in out["retry"]
    assert out["named"] and out["after"].startswith("Press a star")
    assert out["sealed"].startswith("Private notes stay unnamed") and out["noRetry"]


def test_a_load_builds_the_sky_once_at_the_width_the_observer_gives() -> None:
    # It was built and painted at a guess of 300 px and again a frame later: 119 of 215 ms at 4x CPU for a sky nobody saw.
    out = _run(
        """
wide = 818; await renderArtWidget(body);
out.widths = [...new Set(all.filter((x) => x.tag === "canvas" && x.width >= 300).map((x) => x.width))];
out.stars = art().artStars().length;
"""
    )
    assert out["stars"] == 3
    assert out["widths"] == [818], "a sky was laid out at a width the card never had"
