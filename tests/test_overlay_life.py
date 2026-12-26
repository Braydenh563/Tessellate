"""Source text: the desk menu is built in a page only the overlay opens, so its one row check reads the file; the rest runs the engine.

The desktop companion's own rides, tricks, walks and habits (L-general-8500): one table with the app's, and nothing without it."""

from __future__ import annotations

import json
import random
import shutil
import subprocess
from pathlib import Path

import pytest

from tessellate.core import desk_companion as dc
from tessellate.core.overlay import behaviour as bh
from tessellate.core.overlay import engine as eng
from tessellate.core.overlay import extras, life, props, sprites as sp
from tessellate.core.overlay.engine_consts import Monitor

ROOT = Path(__file__).resolve().parents[1]
LIFE = ROOT / "frontend" / "img" / "desk" / "life"
AREA = (0, 0, 1920, 1040)


def _engine(own=None, seed=3, gait="walk", **kw):
    e = eng.Engine((160, 200), [Monitor(AREA, 96)], rng=random.Random(seed), gait=gait, now=0.0, **kw)
    if own is not None:
        e.set_life(own)
    return e


def _run(e, seconds, step=1 / 15):
    seen = []
    for i in range(int(seconds / step)):
        seen.append(e.update(i * step))
    return seen


@pytest.mark.skipif(shutil.which("node") is None, reason="needs node")
def test_the_table_is_the_apps_own():
    out = subprocess.run([shutil.which("node"), "scripts/render_desk_life.js", "--print"], cwd=ROOT, capture_output=True, text=True, timeout=60, check=True)
    assert json.loads(out.stdout) == json.loads((LIFE / "life.json").read_text(encoding="utf-8")), "run node scripts/render_desk_life.js"


def test_every_ride_and_glyph_has_its_picture():
    t = life.tables()
    tricks = [t["plain"], *(row for group in t["tricks"].values() for row in group.values())]
    assert len(t["rides"]) >= 17 and tricks
    assert not [n for n in t["rides"] if not (LIFE / f"ride_{n}.png").is_file()]
    assert not [g for g, *_ in tricks if not (LIFE / f"glyph_{g}.png").is_file()]
    for _g, _c, start, move, body, n, name in tricks:
        assert name
        assert start in t["from"] and len(t["paths"][f"{move}{n}"]) == n and (body in t["bodies"] or not body)


def test_a_ride_suits_its_rider_and_is_not_the_last_one():
    rng, bunny, atlas = random.Random(1), life.Life({"animal": "bunny"}), life.Life(atlas=True)
    last, seen = "", []
    for _ in range(200):
        name = bunny.ride_for(rng, True, last)
        assert name and name != last
        seen.append(name)
        last = name
    assert seen.count("pogo") > 60 and len(set(seen)) > 4
    up = {bunny.ride_for(rng, False) for _ in range(200)}
    assert all(bunny.ride(n)["on"] == "air" for n in up), "only what flies goes up"
    assert {atlas.ride_for(rng, True) for _ in range(100)} <= set(life.tables()["atlas"])


def test_every_ride_gets_there_and_shows_itself():
    for name, row in life.tables()["rides"].items():
        own = life.Life({})
        own.ride_for = lambda _rng, _level, _last="", name=name: name  # type: ignore[method-assign]
        e = _engine(own)
        _run(e, 0.5)
        e.state, e.state_until = "stand", 1e9
        x0, goal = e.x, (e.x - 700.0 if e.x > 900 else e.x + 700.0, e.y)
        e._ride_weight(goal, True)
        e._start_warp("ride", goal, "stand", 0.5)
        outs = [e.update(0.5 + i / 30) for i in range(int(e.warp["w"].total * 30) + 2)]
        shown = [o for o in outs if o.fx and o.fx[0] == f"ride:{name}"]
        assert len(shown) > 40, name
        assert abs(e.x - goal[0]) < 2 and abs(e.x - x0) > 600, name
        steps = [abs(b.x - a.x) + abs(b.y - a.y) for a, b in zip(outs, outs[1:])]
        assert max(steps) < 60, (name, max(steps))
        lift = max(outs[0].y - o.y for o in outs)
        assert (lift < 3) if row["on"] == "ground" else lift > 15, (name, lift)


def test_habits_change_what_it_picks():
    bh_free = _engine().mind
    table = bh_free.weights(0.0, "walk", 12)
    assert life.TRICK not in dict(table), "no life, no trick"
    reading = {"animal": "bunny"}
    own = life.Life(reading)
    assert own.leans, "a bunny has habits"
    bh_free.life = own
    leaned = dict(bh_free.weights(0.0, "walk", 12))
    plain = dict(table)
    assert life.TRICK in leaned
    for act, by in own.leans.items():
        if act in plain and plain[act]:
            assert leaned[act] == pytest.approx(plain[act] * by)


def test_every_leaning_and_trick_lands_on_a_real_act():
    extras.register()
    t = life.tables()
    for key, name in (("animal", "kind"), ("costume", "costume")):
        for who in t["leans"][name]:
            assert set(life.Life({key: who}).leans) <= set(bh.ACTIVITIES), who


def test_the_trick_draws_and_moves_the_body():
    extras.register()
    own = life.Life({"costume": "thor"})
    name = own.prop(12)[0]
    box = (100.0, 60.0, 200.0, 220.0)
    layers = [life.trick_layer((300, 300), name, u / 20, box, 1) for u in range(20)]
    assert layers[0].getbbox() is None and layers[-1].getbbox() is None, "nothing left hanging"
    assert sum(1 for la in layers if la.getbbox()) > 8
    assert props._spec_of(name) is props.TRICK_SPEC
    assert any(own.body(u / 20) != own.body(0.0) for u in range(20))
    e = _engine(own)
    _run(e, 0.3)
    e._start_act(life.TRICK, 0.3)
    seen = [e.update(0.3 + i / 20) for i in range(48)]
    assert any(o.prop and o.prop[0] == name for o in seen)


def test_a_step_of_its_own():
    assert life.Life({"animal": "bunny"}).step == "hop"
    kinds = life.tables()["steps"]
    assert life.Life({"animal": kinds["plod"][0]}).pace < 1.0 < life.Life({"animal": kinds["scamper"][0]}).pace


def test_a_waddler_rocks_as_it_walks():
    own = next(o for o in (life.Life({"animal": k}) for k in ("penguin", "duck", "turtle", "bear")) if o.step == "waddle")
    leans = {}
    for name, given in (("waddle", own), ("plain", None)):
        e = _engine(given)
        e.state, e.vx_px, e.turn_to = "walk", 60.0, 0
        leans[name] = []
        for n in range(40):
            e.travel = n * 4.0
            leans[name].append(e._ground_pose(0.0, "walk")[2])
    assert max(leans["waddle"]) - min(leans["waddle"]) > 0.05 > max(leans["plain"]) - min(leans["plain"])


def test_no_life_changes_nothing_and_reduced_motion_rides_nothing():
    a, b = _run(_engine(), 240), _run(_engine(), 240)
    assert a == b
    assert not any(o.fx and o.fx[0].startswith("ride:") for o in a)
    still = _run(_engine(life.Life({"costume": "witch"}), reduced=True), 240)
    assert not any((o.fx and o.fx[0].startswith("ride:")) or (o.prop and o.prop[0].startswith(life.TRICK)) for o in still)


def test_what_the_app_says_is_cleaned_and_kept_for_its_own_look(monkeypatch):
    assert life.clean({"costume": "thor", "animal": "", "hand": 3, "mood": "<b>", "name": "x"}) == {"costume": "thor"}
    assert life.clean("thor") == {}
    own = life.of("abc", {"look": "abc", "is": {"costume": "thor"}})
    other = life.of("abc", {"look": "zzz", "is": {"costume": "thor"}})
    assert own.own and not other.own
    assert life.of(sp.LOOKS[0], None).atlas
    still = life.of("abc", {"look": "abc", "is": {"costume": "thor", "off": "ridetrick"}})
    assert still.trick is None and not still.ride_weight(True) and not still.ride_for(random.Random(1), True), "the app's switches hold here"
    assert not life.of(sp.LOOKS[0], {"look": sp.LOOKS[0], "is": {"off": "ride"}}).ride_weight(True)
    kept = {}
    monkeypatch.setattr(dc, "_pref", lambda k, d=None: kept.get(k, d))
    monkeypatch.setattr(dc, "_set_pref", lambda k, v: kept.__setitem__(k, v))
    monkeypatch.setattr(dc.capture, "complete", lambda _k: True)
    figure = {"atlas": False, "sig": "1a2b3c4d5e6f", "life": {"costume": "thor", "mood": "cool"}}
    key = dc.figure_key({"who": "me", "figure": figure})
    dc._look_in_force({"who": "me", "look": "masculine", "figure": figure}, "masculine")
    assert key and kept[dc.LIFE_PREF] == {"look": key, "is": {"costume": "thor", "mood": "cool"}}


def test_a_missing_table_is_no_life(monkeypatch):
    monkeypatch.setattr(life, "tables", dict)
    assert life.of(sp.LOOKS[0], None) is None


def test_the_menu_asks_for_the_trick_and_a_ride():
    own = life.Life({"costume": "thor"})
    e = _engine(own)
    _run(e, 1.0)
    assert e.command("trick", 1.0) and e.act == life.TRICK
    e = _engine(own)
    _run(e, 1.0)
    assert e.command("ride", 1.0) and e.warp and e.warp["kind"] == "ride"
    assert not e.ride_asked
    atlas = _engine(life.Life(atlas=True), gait="float")
    _run(atlas, 1.0)
    assert atlas.command("ride", 1.0) and atlas.warp["kind"] == "ride"
    assert not _engine().command("trick", 0.0)
    menu = (ROOT / "frontend" / "js" / "desk-companion.js").read_text(encoding="utf-8")
    for name in ("trick", "ride"):
        assert name in dc.FIGURE_COMMANDS and f'"{name}", motion' in menu
    assert own.trick_name and not life.Life(atlas=True).trick_name
