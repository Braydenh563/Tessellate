"""Source text: movement is timed in a browser (sweep companionlife.js), so the rules are read from the files the app loads.

Small life, tricks, rides and walks of the companions (L-general-8500): the pure parts run in Node, against the files the app loads."""

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

JS = Path(__file__).resolve().parents[1] / "frontend" / "js"
pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="node runs the pure functions")
STUB = """
const nmb = {}; const window = { AvatarKit: {} }; const document = {};
const NMB_CURVE = {}; const isAtlasSeed = (s) => s === "atlas";
"""


def run(files, body):
    source = STUB + "\n".join((JS / f).read_text(encoding="utf-8") for f in files) + f"\nconsole.log(JSON.stringify((() => {{{body}}})()));"
    out = subprocess.run(["node", "-e", source], capture_output=True, text=True, timeout=30, check=False)
    assert out.returncode == 0, out.stderr[-800:]
    return json.loads(out.stdout)


def names(file, table):
    text = (JS / file).read_text(encoding="utf-8")
    start = text.index(f"const {table} = {{")
    return text[start : text.index("\n  };", start)]


def test_every_costume_has_a_trick_and_a_lean_and_each_trick_can_be_drawn():
    costumes = set(re.findall(r"^    (\w+): ", names("avatars-costumes.js", "NM_COSTUMES"), re.M))
    got = run(["avatars-micro.js"], """
      const { TRICKS, GLYPH, PATH, BODY } = nmb.micro; const bad = [];
      for (const group of Object.values(TRICKS)) for (const [k, t] of Object.entries(group)) if (!GLYPH[t.glyph] || !PATH[t.move] || !BODY[t.body] || !t.name) bad.push(k);
      return { costumes: Object.keys(TRICKS.costume), bad };""")
    leans = names("avatars-acts.js", "NAME_MARK_BUDDY_COSTUMES")
    assert got["bad"] == []
    assert costumes and costumes - set(got["costumes"]) == set()
    assert [c for c in sorted(costumes) if f"{c}: {{" not in leans] == []


def test_the_small_moves_never_repeat_and_leave_out_what_the_figure_lacks():
    got = run(["avatars-micro.js"], """
      const { weights, choose } = nmb.micro; const seen = {}; let last = ""; let twice = 0;
      const w = weights({ mood: "happy", kind: "cat" });
      for (let i = 0; i < 400; i += 1) { const c = choose(w, last, (i * 0.618) % 1); if (c === last) twice += 1; seen[c] = 1; last = c; }
      return { twice, seen: Object.keys(seen), typing: weights({ typing: true, feet: true }), calm: weights({}), sleepy: weights({ mood: "sleepy" }) };""")
    assert got["twice"] == 0
    assert not {"tail", "tap", "admire"} & set(got["seen"])
    assert len(got["seen"]) >= 6
    assert got["typing"]["around"] == got["typing"]["tap"] == got["typing"]["perk"] == 0
    assert got["sleepy"]["slowblink"] > got["calm"]["slowblink"]


def test_a_ride_suits_its_rider_and_the_way_and_is_never_the_last_one():
    got = run(["companion-rides.js"], """
      const { rideFor, RIDES, OWN, ANY, ATLAS } = nmb.rides; const wizard = { costume: "wizardpupil" }; const out = { wrong: [], unknown: [] };
      for (const names of [...Object.values(OWN).flatMap((g) => Object.values(g)), ANY, ATLAS]) for (const n of names) if (!RIDES[n]) out.unknown.push(n);
      for (let i = 0; i < 60; i += 1) { const r = rideFor({ reading: wizard, dy: 300, last: "broom", share: i / 60, roll: ((i * 7) % 60) / 60 }); if (r === "broom" || RIDES[r].on !== "air") out.wrong.push(r); }
      out.own = rideFor({ reading: wizard, share: 0, roll: 0 });
      out.atlas = [0, 0.3, 0.6, 0.99].map((roll) => rideFor({ atlas: true, share: 0.99, roll }));
      return out;""")
    assert got["unknown"] == []
    assert got["wrong"] == []
    assert got["own"] == "broom"
    assert set(got["atlas"]) <= {"book", "plane", "leaf", "carpet"}


def test_a_ride_starts_and_ends_where_the_companion_does_and_never_jumps():
    got = run(["companion-rides.js"], """
      const { RIDES, pathAt, rideTime } = nmb.rides; const out = {};
      for (const [name, spec] of Object.entries(RIDES)) for (const [dx, dy] of [[-1200, 0], [500, spec.on === "air" ? 300 : 0]]) {
        const T = rideTime(spec, Math.hypot(dx, dy)); const n = Math.round((T * 0.72) / 16.7); let most = 0; let was = pathAt(spec, 0, dx, dy, 58, 6);
        const first = Math.hypot(was[0] - dx, was[1] - dy);
        for (let i = 1; i <= n; i += 1) { const p = pathAt(spec, i / n, dx, dy, 58, 6); most = Math.max(most, Math.hypot(p[0] - was[0], p[1] - was[1])); was = p; }
        out[`${name} ${dx}`] = { most, off: first + Math.hypot(was[0], was[1]) };
      }
      return out;""")
    assert max(v["off"] for v in got.values()) < 0.01
    assert max(v["most"] for v in got.values()) < 40, {k: v for k, v in got.items() if v["most"] >= 40}


def test_each_creature_walks_one_way_and_the_sheet_knows_every_way():
    steps = run(["companion-rides.js"], "return nmb.rides.STEPS;")
    kinds = [k for group in steps.values() for k in group]
    css = (JS.parent / "css" / "companion-travel-lazy.css").read_text(encoding="utf-8")
    assert len(kinds) == len(set(kinds))
    assert [s for s in steps if f'[data-step="{s}"]' not in css] == []


def test_every_leaning_names_an_act_that_exists():
    """A leaning on a name no act has does nothing, silently: the otter floated and the parrot emoted on paper only."""
    acts = (JS / "avatars-acts.js").read_text(encoding="utf-8")
    every = acts + (JS / "companion-menu.js").read_text(encoding="utf-8") + (JS / "avatars-micro.js").read_text(encoding="utf-8")
    for table in ("NAME_MARK_BUDDY_KINDS", "NAME_MARK_BUDDY_COSTUMES"):
        body = re.search(rf"const {table} = \{{(.*?)\n  \}};", acts, re.S).group(1)
        leans = set(re.findall(r"(\w+): [\d.]+", body))
        assert len(leans) > 8
        missing = {n for n in leans if not re.search(rf"\b{n}: \{{ ms:", every)}
        assert not missing, (table, missing)


def test_a_ride_asked_for_goes_somewhere_and_comes_home_and_is_not_offered_while_it_may_not():
    got = run(["companion-rides.js"], """
      document.getElementById = () => ({ dataset: {} }); globalThis.innerWidth = 1440; const K = (globalThis.AvatarKit = window.AvatarKit); const went = []; let stay = false; let room = true;
      Object.assign(K, { nameMarkBuddyNoTravel: () => stay, nameMarkBuddyActOff: () => false, nameMarkBuddyTab: () => "library", nameMarkBuddyIndexReset() {},
        nameMarkBuddyChoose: (_t, _o, at) => (room ? { x: at[0], y: at[1] } : null), nameMarkBuddyMoveTo: (_b, spot) => went.push([spot.x, nmb.travelForce]) });
      Object.assign(nmb, { x: 1300, y: 700, pose: "stand", measure: { obstacles: () => [] } });
      const out = { asked: nmb.rides.go(), went: [...went], after: nmb.travelForce, home: nmb.home.x, row: nmb.rides.menu().map((m) => m.label) };
      room = false; out.full = nmb.rides.go(); nmb.pinned = true; out.pinned = nmb.rides.menu().length; nmb.pinned = false; stay = true; out.still = [nmb.rides.go(), nmb.rides.menu().length];
      return { ...out, count: went.length };""")
    assert got["asked"] is True
    assert got["went"][0][1] == "ride"
    assert 1300 - got["went"][0][0] > 190
    assert (got["after"], got["home"], got["row"]) == ("", 1300, ["ph:rocket-launch Go for a ride"])
    assert (got["full"], got["pinned"], got["still"], got["count"]) == (False, 0, [False, 0], 1)


def test_a_new_face_takes_up_the_move_where_the_old_one_was():
    text = (JS / "avatars-mind.js").read_text(encoding="utf-8")
    start = text.index("  function nameMarkBuddyGoesOn(old, next) {")
    fn = text[start : text.index("\n  }\n", start) + 4]
    got = run([], fn + """
      const anim = (animationName, currentTime, playbackRate = 1) => ({ animationName, currentTime, playbackRate, effect: {} });
      const figure = (...list) => ({ getAnimations: () => list });
      const next = figure(anim("beat", 0), anim("beat", 0), anim("new", 0), anim(undefined, 5));
      nameMarkBuddyGoesOn(figure(anim("beat", 900, 1.1), anim("beat", 400), anim(undefined, 77)), next);
      return next.getAnimations().map((a) => [a.currentTime, a.playbackRate]);""")
    assert got == [[900, 1.1], [400, 1], [0, 1], [5, 1]]
