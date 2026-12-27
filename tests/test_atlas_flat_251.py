"""Source text: the flat figure and the rest's waiting wake, lifted from the script text and run in node's vm with fakes and a fixed clock; the browser numbers are in companioncpu.js and companioncpu.js SWEEP=flat.

L-ui-modernisation-251: while the page scrolls, Atlas's 926-element figure is swapped for one picture of its held pose
(an `<img>` of an SVG `<foreignObject>` copy, `atlasTailCalm.flat`) and swapped back at the quiet spell. Holding the loops
alone left +1.16 ms a wheel step over off (cap 1, never widened); only a figure out of the render tree reached off.
companioncpu.js RUNS=5 with this: +0.53 ms a step, idle +25 ms/s. Two things made it pay: the rest draws the picture
ahead, and a wheel from rest (or a pointer move just before one) leaves the rest's wake waiting until the hold ends, so
the rest's picture is still the pose and swaps in on the first step; and a pointer near the companion (`data-nmb-far`)
changes no picture.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from tests._js_scope import unwrapped, unwrapped_whole

ROOT = Path(__file__).resolve().parents[1]
_JS = ROOT / "frontend" / "js"
# The flat figure moved to atlas-flat.js (L624, the 800-line bar); read back in its old place so the blocks below still cut it.
_LIFE = unwrapped((_JS / "atlas-life.js").read_text(encoding="utf-8"))
_FLAT = unwrapped((_JS / "atlas-flat.js").read_text(encoding="utf-8"))
_AT = _LIFE.rindex("\n", 0, _LIFE.index("//: Every waker, now")) + 1
LIFE = _LIFE[:_AT] + _FLAT + "\n" + _LIFE[_AT:]
needs_node = pytest.mark.skipif(not shutil.which("node"), reason="needs node")


def _block(src: str, start: str, end: str) -> str:
    i = src.index(start)
    return src[i : src.index(end, i)]


HARNESS = r"""
let clock = 0;
const timers = [];
const setTimeout = (fn, ms) => { timers.push({ fn, at: clock + (ms || 0), id: timers.length + 1 }); return timers.length; };
const clearTimeout = (id) => { const t = timers.find((x) => x.id === id); if (t) t.fn = null; };
const advance = (ms) => {
  const end = clock + ms;
  for (;;) {
    const due = timers.filter((t) => t.fn && t.at <= end).sort((a, b) => a.at - b.at)[0];
    if (!due) break;
    clock = due.at;
    const fn = due.fn;
    due.fn = null;
    fn();
  }
  clock = end;
};
const afterFrames = (fn) => setTimeout(fn, 1); // the next frame, 1 ms away here
const performance = { now: () => clock };
const listeners = {};
const calls = [];
const anim = (name) => ({ name, playState: "running", effect: { getComputedTiming: () => ({ iterations: Infinity }) }, pause() { calls.push("pause:" + name); this.playState = "paused"; }, play() { calls.push("play:" + name); this.playState = "running"; } });
const loops = [anim("shimmer")];
const document = {
  addEventListener: (type, fn) => { (listeners[type] ||= []).push(fn); },
  getElementById: (id) => (id === "nm-buddy" ? { getAnimations: () => loops, querySelectorAll: () => ["box"] } : null),
  documentElement: { attrs: {}, hasAttribute(n) { return n in this.attrs; }, setAttribute(n, v) { this.attrs[n] = v; }, removeAttribute(n) { delete this.attrs[n]; } },
};
const fire = (type) => (listeners[type] || []).forEach((fn) => fn({ type, target: {} }));
const atlasRigWake = () => calls.push("rigWake");
const atlasRigFrame = () => {};
const atlasTailCalm = () => {};
atlasTailCalm.rest = { at: -1e6, wake: new Set(), after: 2000 };
atlasTailCalm.rest.stir = () => calls.push("stir");
atlasTailCalm.flat = { hold: () => calls.push("hold"), release: () => calls.push("release") };
"""


def _run(body: str) -> dict:
    rest_quiet = _block(LIFE, "atlasTailCalm.rest.quiet = ", "//: **The desk window rests too**")
    move_ms = re.search(r"const ATLAS_REST_MOVE_MS = \d+;", LIFE).group(0)
    passing = _block(LIFE, "atlasTailCalm.pass = () => {", "//: Typing in a field is not the companion's business")
    wake = _block(LIFE, 'for (const type of typeof document.addEventListener === "function" ? ["pointermove"', "//: **Held while the page scrolls**")
    hold = _block(LIFE, "atlasTailCalm.scroll = {", "//: End of the scroll hold.")
    pressed = _block(LIFE, "atlasTailCalm.rest.pressed = ", "atlasTailCalm.rest.lighten = ")
    code = HARNESS + move_ms + pressed + rest_quiet + passing + wake + hold + body
    run = subprocess.run(["node", "-e", code], capture_output=True, text=True, timeout=60)
    assert run.returncode == 0, run.stderr[-1500:]
    return json.loads(run.stdout)


@needs_node
def test_a_wheel_from_rest_holds_the_rest_pose_and_wakes_it_after_the_picture_goes() -> None:
    got = _run(
        """
fire("wheel");
const quiet = atlasTailCalm.rest.quiet();
advance(1);
const during = calls.slice();
advance(atlasTailCalm.scroll.quiet + 1);
process.stdout.write(JSON.stringify({ quiet, during, after: calls, later: atlasTailCalm.rest.stirLater, restQuiet: atlasTailCalm.rest.quiet() }));
"""
    )
    # The rest still holds while the wake waits: the once-a-second frames that ask must not play its loops mid-hold.
    assert got["quiet"] is True
    assert got["during"] == ["pause:shimmer", "hold"], "no stir before the hold: the rest's picture is still the pose"
    # The picture goes first, then the loops, then the rest's wake.
    assert got["after"][2:] == ["release", "play:shimmer", "rigWake", "stir"]
    assert got["later"] is False and got["restQuiet"] is False


@needs_node
def test_a_pointer_move_wakes_after_a_moment_unless_a_wheel_comes_first() -> None:
    got = _run(
        """
fire("pointermove");
advance(ATLAS_REST_MOVE_MS - 1);
const waiting = calls.slice();
advance(2);
const moved = calls.slice();
calls.length = 0; atlasTailCalm.rest.at = -1e6; loops[0].playState = "running";
fire("pointermove"); advance(5); fire("wheel"); advance(1);
const held = calls.slice();
advance(ATLAS_REST_MOVE_MS + atlasTailCalm.scroll.quiet);
process.stdout.write(JSON.stringify({ ms: ATLAS_REST_MOVE_MS, waiting, moved, held, after: calls }));
"""
    )
    assert 50 <= got["ms"] <= 150, "long enough for a hand to reach the wheel, too short to see"
    assert got["waiting"] == [] and got["moved"] == ["stir"]
    assert got["held"] == ["pause:shimmer", "hold"]
    assert got["after"].count("stir") == 1 and got["after"][-1] == "stir"


@needs_node
def test_any_other_input_wakes_at_once_even_during_a_moves_wait() -> None:
    got = _run(
        """
fire("pointermove"); advance(5); fire("pointerdown"); advance(1);
const down = calls.slice();
advance(1000);
calls.length = 0; atlasTailCalm.rest.at = -1e6;
fire("touchstart"); advance(1);
process.stdout.write(JSON.stringify({ down, all: calls, touch: calls.slice() }));
"""
    )
    assert got["down"] == ["stir"]
    assert got["touch"] == ["stir"]  # A key was the second input here; a key wakes it no more (test_companion_key_rest_1222.py).


FLAT = _block(LIFE, "//: End of the scroll hold.", "//: Every waker, now")

FLAT_HARNESS = r"""
const document = { documentElement: { id: "root" }, getElementById: () => null };
const atlasTailCalm = () => {};
atlasTailCalm.scroll = { held: null };
atlasTailCalm.rest = { held: null };
"""


def _flat(body: str) -> dict:
    run = subprocess.run(["node", "-e", FLAT_HARNESS + FLAT + body], capture_output=True, text=True, timeout=60)
    assert run.returncode == 0, run.stderr[-1500:]
    return json.loads(run.stdout)


@needs_node
def test_what_a_change_makes_stale() -> None:
    got = _flat(
        """
const f = atlasTailCalm.flat;
const el = { getAttribute: () => "atl-x" };
const m = (attributeName, extra = {}) => ({ type: "attributes", attributeName, target: el, oldValue: null, ...extra });
const out = {};
f.styles = new Map(); f.dirty = new Set();
out.far = f.quiet(m("data-nmb-far")); out.hush = f.quiet(m("data-nmb-hush")); out.tail = f.quiet(m("data-atl-tail")); out.cls = f.quiet(m("class"));
out.rootFar = f.quiet(m("data-nmb-far", { target: document.documentElement }));
f.mark(m("d")); out.d = f.dirty.size;
f.mark(m("data-nmb-far")); out.farDirty = f.dirty.size;
const calmEl = { getAttribute: () => "atl-x atl-calm" };
f.mark(m("class", { target: calmEl, oldValue: "atl-x" })); out.calm = f.dirty.has(calmEl);
f.mark(m("class", { oldValue: "atl-y" })); out.cls = f.dirty.has(el);
const blinkEl = { getAttribute: () => "atl-eye atl-blinking" };
out.blink = f.blink({ type: "attributes", attributeName: "class", target: blinkEl, oldValue: "atl-eye" });
f.mark({ type: "childList", target: el }); out.child = f.styles;
f.styles = new Map(); f.mark(m("data-theme", { target: document.documentElement })); out.root = f.styles;
process.stdout.write(JSON.stringify(out));
"""
    )
    assert got["far"] and got["hush"] and got["tail"] and not got["rootFar"]
    # The rest's pause (`atl-calm`) draws nothing: marked, each tab switch read every part again (L-general-1786).
    assert got["calm"] is False
    # A path's `d` is carried by the copy; the flags are quiet; a class marks its element.
    assert got["d"] == 0 and got["farDirty"] == 0 and got["cls"] is True
    assert got["blink"] is True
    assert got["child"] is None and got["root"] is None


@needs_node
def test_a_part_nothing_draws_is_left_out_but_never_a_paint_server() -> None:
    got = _flat(
        """
const f = atlasTailCalm.flat;
const base = new Proxy({}, { get: () => new Proxy({}, { get: () => "" }) });
const part = (display, opacity, server) => ({
  src: { namespaceURI: "http://www.w3.org/1999/xhtml", localName: "span", parentNode: {}, getAttribute: () => null, closest: () => (server ? {} : null) },
  cs: { opacity, getPropertyValue: (p) => (p === "display" ? display : p === "opacity" ? opacity : "") },
});
const off = (p, root = false) => f.styleOf(p.src, p.cs, {}, root, base).off;
process.stdout.write(JSON.stringify({ none: off(part("none", "1")), clear: off(part("block", "0")), shown: off(part("block", "0.5")), server: off(part("none", "0", true)), root: off(part("none", "0"), true) }));
"""
    )
    assert got == {"none": True, "clear": True, "shown": False, "server": False, "root": False}


@needs_node
def test_the_swap_back_gives_each_css_loop_its_time_and_the_holds_their_new_loop() -> None:
    """`display: none` ends a CSS animation; the style makes a new one when the parts return."""
    got = _flat(
        """
const f = atlasTailCalm.flat;
const el = {}; const box = { contains: (x) => x === el };
const a = (name, t, state) => ({ animationName: name, currentTime: t, playState: state, effect: { target: el, pseudoElement: null }, pause() { this.playState = "paused"; } });
const old = [a("sway", 1234, "paused"), a("glow", 50, "running")];
const buddy = { getAnimations: () => old };
const kept = f.keep(buddy, box);
atlasTailCalm.scroll.held = [old[0]];
atlasTailCalm.rest.held = [old[1]];
const fresh = [a("sway", 0, "running"), a("glow", 0, "running")];
f.restore({ getAnimations: () => fresh }, kept);
process.stdout.write(JSON.stringify({ t: fresh.map((x) => x.currentTime), s: fresh.map((x) => x.playState), scroll: atlasTailCalm.scroll.held[0] === fresh[0], rest: atlasTailCalm.rest.held[0] === fresh[1] }));
"""
    )
    assert got == {"t": [1234, 50], "s": ["paused", "running"], "scroll": True, "rest": True}


@needs_node
def test_the_swap_back_reads_every_loop_before_it_writes_one() -> None:
    """A loop's state read after another's clock was set settled the style again, 62 times at the end of each scroll."""
    got = _flat(
        """
const f = atlasTailCalm.flat;
const el = {}; const order = [];
const a = (name) => ({ animationName: name, get playState() { order.push("read"); return "running"; }, get currentTime() { return 5; },
  set currentTime(t) { order.push("write"); }, effect: { target: el, pseudoElement: null }, pause() { order.push("write"); } });
const kept = ["sway", "glow", "turn"].map((name) => ({ a: {}, el, name, pseudo: null, t: 1, paused: true }));
f.restore({ getAnimations: () => ["sway", "glow", "turn"].map(a) }, kept);
process.stdout.write(JSON.stringify(order));
"""
    )
    assert got == ["read"] * 3 + ["write"] * 6


def test_the_hold_swaps_and_releases_and_the_css_takes_the_parts_out() -> None:
    hold = _block(LIFE, "atlasTailCalm.scroll = {", "//: End of the scroll hold.")
    start = _block(hold, "atlasTailCalm.scroll.start = ", "atlasTailCalm.scroll.end = ")
    assert start.index("a.pause()") < start.index("atlasTailCalm.flat?.hold(")
    end = _block(hold, "atlasTailCalm.scroll.end = ", "for (const type of")
    assert end.index("atlasTailCalm.flat?.release()") < end.index("a.play()")
    css = (ROOT / "frontend" / "css" / "07-whiteboard-misc.css").read_text(encoding="utf-8")
    assert ".atl-figure-box[data-atl-flat] > :not(.atl-flat) { display: none; }" in css
    # The picture is drawn ahead at rest and dropped when the rest ends.
    sync = _block(LIFE, "atlasTailCalm.rest.sync = ", "//: Typing in a field")
    assert "atlasTailCalm.flat?.soon(" in sync and "atlasTailCalm.flat?.lapse()" in sync


def test_the_copy_slices_in_a_frame_not_a_timer() -> None:
    """L-general-1110: a `setTimeout` slice was a new task, whose clock moved every running animation on the page, so
    each slice's first style read restyled 582 to 1,209 elements (122 to 444 ms forced over 8 tab visits at 4x). A slice
    in the frame's rAF reads at the frame's own clock: 7 to 28 elements, 41 to 85 ms."""
    copy = _block(LIFE, "atlasTailCalm.flat.copy = ", "atlasTailCalm.flat.draw = ")
    assert "afterFrames(go, 1)" in copy
    assert "setTimeout(go" not in copy and "afterLayout" not in copy


def test_the_quiet_flags_are_read_by_no_drawn_rule() -> None:
    """`flat.quiet` skips `data-nmb-far`, `data-nmb-hush` and `data-atl-tail`, `flat.calm` the rest's pause: a rule that drew from either would leave the picture stale."""
    css = "\n".join(p.read_text(encoding="utf-8") for p in (ROOT / "frontend" / "css").glob("*.css"))
    assert "data-atl-tail" not in css
    for flag, only in (("data-nmb-far", {"pointer-events"}), ("data-nmb-hush", {"pointer-events"}), ("atl-calm", {"animation-play-state"})):
        rules = list(re.finditer(r"(?:(?<=[{}])|\A)[^{}]*%s[^{}]*\{([^}]*)\}" % re.escape(flag), css))
        assert rules, flag
        for m in rules:
            props = {d.split(":")[0].strip() for d in m.group(1).split(";") if d.strip()}
            assert props == only, m.group(0)


@needs_node
def test_the_picture_watches_on_the_figures_own_observer_and_gives_it_back() -> None:
    """No observer of its own (test_frontend_wake_sources): the flat picture lends the rig's, and `unshare` puts the
    rig's options back so a moving figure stops feeding records; records still queued are read, not dropped."""
    motion = unwrapped_whole(ROOT / "frontend" / "js" / "atlas-motion.js")
    code = (
        _block(motion, "atlasRigWake.share = ", "function atlasRigFrame(")
        + r"""
function atlasRigWake() {}
""".replace("function atlasRigWake() {}\n", "")
    )
    code = "const atlasRigWake = {};\n" + code + r"""
const seen = [];
const observer = {
  opts: new Map(), queued: [{ type: "attributes", attributeName: "d" }],
  observe(el, o) { this.opts.set(el, o); }, disconnect() { this.opts.clear(); }, takeRecords() { const q = this.queued; this.queued = []; return q; },
};
const host = { id: "nm-buddy" }, root = { id: "root" };
const own = { attributes: true, attributeFilter: ["class"] };
const rig = { observer, attrs: own, targets: new Set([host]), onRecords: (r) => seen.push(r.length) };
observer.observe(host, own);
const box = { atlasRig: rig };
const lent = atlasRigWake.share(box, [[host, { subtree: true }], [root, { attributes: true }]]);
const during = { shared: rig.shared, host: observer.opts.get(host), root: !!observer.opts.get(root) };
atlasRigWake.unshare(box);
const none = atlasRigWake.share({}, []);
process.stdout.write(JSON.stringify({ same: lent === observer, during, after: { shared: rig.shared, host: observer.opts.get(host) === own, root: observer.opts.has(root) }, seen, none }));
"""
    run = subprocess.run(["node", "-e", code], capture_output=True, text=True, timeout=60)
    assert run.returncode == 0, run.stderr[-1500:]
    got = json.loads(run.stdout)
    assert got["same"] is True and got["none"] is None
    assert got["during"] == {"shared": True, "host": {"subtree": True}, "root": True}
    assert got["after"] == {"shared": False, "host": True, "root": False}
    assert got["seen"] == [1], "a record queued at the hand-back is read by the rig and the picture"


def test_the_rig_reads_only_its_own_records_while_lent() -> None:
    motion = unwrapped_whole(ROOT / "frontend" / "js" / "atlas-motion.js")
    rig = _block(motion, "rig.onRecords = (all) => {", "rig.targets = new Set(")
    #: Through `globalThis`: atlas-life.js is a lazy bundle (and desktop-companion.html loads atlas-motion.js
    #: without it), and a bare name not yet declared throws past `?.`.
    assert "globalThis.atlasTailCalm?.flat?.take(all)" in rig
    assert "rig.targets.has(r.target)" in rig and "attributes.attributeFilter.includes(r.attributeName)" in rig
    assert "new MutationObserver" not in LIFE, "the picture keeps no observer of its own"


@needs_node
def test_a_pointer_passing_by_wakes_only_once_it_settles() -> None:
    # L-ui-modernisation-367: a pass across the companion (a move every 40ms) played about a hundred held loops 100ms in,
    # and every frame of the pass after that restyled them (companionlag.js at 4x: +40 to +48 ms an event over companion off).
    got = _run(
        """
const noFigure = (fire("pointermove"), document.documentElement.hasAttribute("data-atlas-pass"));
advance(1000); calls.length = 0; atlasTailCalm.rest.at = -1e6;
globalThis.AvatarKit = { nameMarkBuddyHeadAt: () => [0, 0, 1] };
for (let i = 0; i < 10; i += 1) { fire("pointermove"); advance(40); }
const passing = calls.slice();
const held = document.documentElement.hasAttribute("data-atlas-pass");
advance(ATLAS_REST_MOVE_MS - 41);
const settling = calls.slice();
const still = document.documentElement.hasAttribute("data-atlas-pass");
advance(2);
const settled = calls.slice();
const stillHeld = document.documentElement.hasAttribute("data-atlas-pass");
advance(1000);
process.stdout.write(JSON.stringify({ passing, settling, settled, held: [noFigure, held, still, stillHeld, document.documentElement.attrs] }));
"""
    )
    # The dashboard emblem's two loops are held through the pass too (only with a figure shown), and a second after it
    # settles they play again.
    assert got["held"] == [False, True, True, True, {}]
    assert got["passing"] == [] and got["settling"] == [], "no wake while the pointer keeps moving"
    assert got["settled"] == ["stir"], "the wake comes once the pointer has been still for the wait"


@needs_node
def test_a_pointer_passing_an_awake_figure_holds_its_loops_until_it_settles() -> None:
    # L-ui-modernisation-367: a pass over a figure moved a moment before (awake, not resting) ran every loop through the
    # pass, each frame a restyle of them (companionlag.js at 4x: pass +40 ms over companion off).
    got = _run(
        """
globalThis.AvatarKit = { nameMarkBuddyHeadAt: () => [0, 0, 1] };
atlasTailCalm.rest.at = performance.now();
const awake = atlasTailCalm.rest.quiet();
calls.length = 0;
const quiet = [];
for (let i = 0; i < 10; i += 1) { fire("pointermove"); advance(40); quiet.push(atlasTailCalm.rest.quiet()); }
const passing = calls.slice();
advance(ATLAS_REST_MOVE_MS);
process.stdout.write(JSON.stringify({ awake, quiet, passing, settled: calls.slice(), after: atlasTailCalm.rest.quiet() }));
"""
    )
    assert got["awake"] is False
    assert got["quiet"] == [True] * 10, "quiet through the pass, so the morph's next beat holds the loops"
    assert got["passing"] == []
    assert got["settled"] == ["stir"] and got["after"] is False, "they play once the pointer is still"


def test_the_emblem_hold_covers_a_pointer_passing_the_companion() -> None:
    # The pass attribute pauses both emblem loops, through the same last-and-as-specific rule the Timeline's scroll uses.
    css = (ROOT / "frontend/css/03-dashboard-widgets.css").read_text(encoding="utf-8")
    for part in ("emblem-float", "emblem-shadow-breathe"):
        assert re.search(r"\[data-atlas-pass\] \.emblem-art\):not\(\.is-still\) \." + part + r"[,\s]", css), part
