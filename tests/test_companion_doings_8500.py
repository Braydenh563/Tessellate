"""Source text: a doing is drawn and moved by CSS in a browser (sweep doings.js), so its table and its rules are read from the files.

The generated companions' own doings (L-general-8500, avatars-doings.js).

The desk's charming acts (tea, a journal, fishing, a blanket) were drawn in Atlas's rig only, so a companion of your own
never did any of them. Each has its props here now, drawn for that figure and loaded only once one has been out and idle.
What it looks like is `scratchpad/ui-sweeps/doings.js`; this holds what a picture cannot.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path
from xml.etree import ElementTree

import pytest

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "frontend" / "js"
DOINGS_JS = JS / "avatars-doings.js"
CSS = (ROOT / "frontend" / "css" / "companion-doings-lazy.css").read_text(encoding="utf-8")
ROWS = (JS / "avatars-acts.js").read_text(encoding="utf-8")
PARTS = ("back", "under", "armL", "armR", "front")
NODE = shutil.which("node")

#: Run the file as the browser would, against the least it reads, and print its table and what `suit` unlocks.
HARNESS = """
const rows = {};
const table = new Proxy(rows, { get: (t, k) => (t[k] ||= { ms: 1000 }) });
globalThis.window = { AvatarKit: { NAME_MARK_BUDDY_ACTS: table, isAtlasSeed: () => false, nmb: {} } };
globalThis.document = { getElementById: () => null };
require(process.argv[1]);
const doings = window.AvatarKit.nmb.doings;
const unlocked = (legs, tail = true) => {
  doings.suit({ querySelector: (sel) => ((sel.includes("tail") ? tail : legs) ? {} : null) });
  return Object.keys(doings.acts).filter((a) => table[a].plain);
};
console.log(JSON.stringify({ acts: doings.acts, legged: unlocked(true), legless: unlocked(false), tailless: unlocked(true, false) }));
"""


@pytest.fixture(scope="module")
def run() -> dict:
    if not NODE:
        pytest.skip("node is not installed")
    out = subprocess.run([NODE, "-e", HARNESS, str(DOINGS_JS)], capture_output=True, text=True, check=True, timeout=60)
    return json.loads(out.stdout)


def _gated() -> str:
    """The one block that animates: everything from its `@media` to the first keyframes."""
    return CSS[CSS.index("@media all {") : CSS.index("@keyframes")]


def test_twenty_or_more_and_each_is_one_of_the_desk_acts(run):
    acts = run["acts"]
    assert len(acts) >= 20
    for act in ("tea", "journal", "fish", "stars", "blanket", "knit", "plant", "sketch", "bubbles", "firefly", "plane",
                "conduct", "dance", "sneeze", "hiccup", "tiptoe", "wavepointer", "rubeyes", "nodoff", "puzzle"):
        assert act in acts
    for act in acts:
        row = re.search(rf"\b{act}: \{{ ([^\n]*?) \}},?\s*$", ROWS, re.M) or re.search(rf"\b{act}: \{{([^}}]*)\}}", ROWS)
        assert row and "atlas: true" in row.group(1), f"{act} has no act row to take its length and weight from"


def test_length_and_weight_are_typed_once(run):
    """The act table's own `ms`, `w` and `cool` are what a generated companion uses; the doings type none."""
    assert not [a for a, spec in run["acts"].items() if {"ms", "w", "cool", "spells"} & set(spec)]


def test_each_act_brings_something_and_its_markup_parses(run):
    for act, spec in run["acts"].items():
        assert len(spec["arms"]) == 2, act
        drawn = [spec[p] for p in PARTS if spec.get(p)]
        assert drawn or spec.get("paws"), f"{act} has no prop"
        for markup in drawn:
            # A doubled attribute or a stray tag draws nothing, and the browser only says so as a refused <style>.
            ElementTree.fromstring(f"<svg>{markup}</svg>")


def test_each_act_shows_its_prop_holds_its_pose_and_has_beats(run):
    show = CSS[: CSS.index("@media all {")]
    gated = _gated()
    for act in run["acts"]:
        assert f"#nm-buddy.nmb-act-{act} .nmd-{act}" in show, f"{act}: its prop is never shown"
        assert re.search(rf":is\([^)]*\.nmb-act-{act}\b", show), f"{act}: its arms are never posed"
        assert len(re.findall(rf"&\.nmb-act-{act}\b[^{{]*\{{ animation:", gated)) >= 1, f"{act}: nothing moves"


def test_in_and_out_the_body_is_up_before_the_prop_goes():
    base = CSS[CSS.index("#nm-buddy .nmd {") :]
    base = base[: base.index("}")]
    assert "opacity: 0;" in base
    assert "calc(var(--motion-slow) * 2)" in base, "the prop must leave after the body has begun to rise"
    act = (JS / "avatars-act.js").read_text(encoding="utf-8")
    assert "nameMarkBuddyHasProps(was)" in act and "nmb.doings?.has(act)" in act


def test_reduced_motion_calm_motion_and_a_hidden_window_get_a_still_picture():
    """Every animation sits under the one gate, so with motion off or the window hidden the pose and prop just stand."""
    gated = _gated()
    head = CSS[: CSS.index("@media all {")]
    assert "animation:" not in head and "animation:" not in CSS[CSS.index("@keyframes") :]
    gate = gated[: gated.index("{", gated.index(":root"))]
    for part in ('data-avatar-motion="off"', "data-atlas-hidden", 'data-motion="reduced"', 'data-buddy-motion="full"'):
        assert part in gate, part


def test_only_compositor_properties_move():
    frames = CSS[CSS.index("@keyframes") :]
    used = set(re.findall(r"[{;]\s*([a-z-]+):", frames))
    assert used <= {"transform", "translate", "rotate", "scale", "opacity"}, used


def test_the_pick_can_choose_them_for_a_generated_figure(run):
    """`plain` is what lifts the pick's Atlas-only gate; a figure without legs keeps the leg ones locked."""
    mind = (JS / "avatars-mind.js").read_text(encoding="utf-8")
    assert "if (spec.atlas && !spec.plain && !nmb.atlasLook) w = 0;" in mind
    assert set(run["legged"]) == set(run["acts"])
    legs = {a for a, spec in run["acts"].items() if spec.get("legs")}
    assert legs and set(run["legless"]) == set(run["acts"]) - legs
    tails = {a for a, spec in run["acts"].items() if spec.get("tail")}
    assert tails == {"tailchase", "tailstretch"} and set(run["tailless"]) == set(run["acts"]) - tails


def test_every_doing_of_the_desk_is_here_but_the_ones_named(run):
    """Atlas's desk acts each have a version for a generated companion; push-ups cannot be drawn on a figure that only faces you."""
    desk = set(re.findall(r"^ +(\w+): \{[^\n]*desk: true", ROWS, re.M))
    assert len(desk) > 35 and desk - set(run["acts"]) == {"pushups"}


def test_a_two_handed_thing_is_not_drawn_behind_the_figures_own(run):
    """A hammer or a book in its hand covered the map and the game: `empty` puts it down, and the sheet hides that arm."""
    for act in ("map", "game", "juggle", "skyfloat", "cardnap", "leanedge"):
        assert run["acts"][act]["empty"] is True, act
        assert f"#nm-buddy.nmb-act-{act} .nmd-bare-{act} >" in CSS, act


def test_loaded_a_while_after_a_generated_companion_is_out_and_never_for_atlas():
    menu = (JS / "companion-menu.js").read_text(encoding="utf-8")
    wake = menu[menu.index("function companionDoingsWake") :]
    wake = wake[: wake.index("const NMB_MIND")]
    assert 'hasAttribute("data-atlas-figure")' in wake and "NMB_DOINGS_IDLE_MS" in wake
    assert "\n  companionDoingsWake();" in wake, "not left to a pick, which rest stops"
    assert 'lazyScript("/js/avatars-doings.js")' in wake
    for page in ("index.html", "desktop-companion.html"):
        assert "avatars-doings" not in (ROOT / "frontend" / page).read_text(encoding="utf-8")


def test_a_second_animation_does_not_hold_the_first_ones_property_before_it_starts():
    """Conducting stood still and twitched at each beat: the finale, filling backwards through its delay, held the arm the beats turn."""
    held = []
    for path in sorted((ROOT / "frontend" / "css").glob("*.css")):
        css = path.read_text(encoding="utf-8")
        frames = {m[1]: set(re.findall(r"[{;]\s*(rotate|translate|scale|transform|opacity)\s*:", m[2])) for m in re.finditer(r"@keyframes ([\w-]+) \{(.*?)\n\}", css, re.S)}
        for m in re.finditer(r"animation:\s*([^;]+);", css):
            before: set[str] = set()
            for part in re.split(r",(?![^(]*\))", m[1]):
                moves = next((frames[w] for w in part.split() if w in frames), set())
                if before & moves and re.search(r"\b(both|backwards)\b", part):
                    held.append(f"{path.name}: {part.strip()}")
                before |= moves
    assert held == []


def test_the_slow_way_out_is_on_before_the_act_is_off():
    """Set after the act's class had gone, the parts were already off on their resting spring: 13% of the way in one frame."""
    act = (JS / "avatars-act.js").read_text(encoding="utf-8")
    leave = act[act.index("const leave = () => {") :]
    leave = leave[: leave.index("\n    };")]
    assert leave.index('classList.add("nmb-unwind")') < leave.index("classList.remove(`nmb-act-${was}`)")
    assert act.count('classList.add("nmb-unwind")') == 1


def test_a_cup_and_a_biscuit_reach_the_lips():
    """They went up and down beside the cheek: a stubby arm turned at its shoulder never gets nearer than that. One long arm brings
    them, its thing turned back by as much as the arm is turned out, so it is level at rest and at the lips."""
    code = DOINGS_JS.read_text(encoding="utf-8")
    out = -int(re.search(r"#nm-buddy \.nmd-level \{ transform: rotate\((-?\d+)deg\)", CSS)[1])
    assert int(re.search(r"#nm-buddy \.nmd-lift \{ transform: rotate\((-?\d+)deg\)", CSS)[1]) == out
    for act, run_ in (("tea", "sip"), ("snack", "bite")):
        row = re.search(rf"\n    {act}: \{{(.*?)\n    \}},", code, re.S)[1]
        assert "lift: (x, y) =>" in row, act
        assert f".nmb-act-{act} .nmd-lifts-{act}" in CSS, "the stubby arm steps back"
        frames = CSS[CSS.index(f"@keyframes nmd-lift-{run_} {{") :].split("\n}", 1)[0]
        assert f"rotate: -{out}deg" in frames, "all the way in to the lips"


def test_a_yawn_opens_its_mouth():
    """A made figure yawned with a closed smile: the yawn's face is the one whose mouth is a yawn."""
    act = (JS / "avatars-act.js").read_text(encoding="utf-8")
    faces = (JS / "avatars.js").read_text(encoding="utf-8")
    assert re.search(r'\{ yawn: "sleepy" \}\)', act)
    assert re.search(r'sleepy: \{[^}]*mouth: "yawn"', faces)
