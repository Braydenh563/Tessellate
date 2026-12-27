"""Source text: a picture needs a browser, so this holds the shape of the drawing rows and their rules.

The creature kinds read from their silhouettes (avatars-kinds.js).

The owner asked for it by name: a pig without a cat's ears, a snake without
arms and legs, a crab that is more than a red blob, real tentacles. The picture
itself is measured in a browser by `CHECK=kinds scratchpad/ui-sweeps/figuresheet.js`
(overlap of each pair of kinds as solid shapes); this holds the structure.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "frontend" / "js"
NAMED = ("pig", "snake", "crab", "octopus", "kraken", "monkey", "otter", "shark", "sheep")

needs_node = pytest.mark.skipif(not shutil.which("node"), reason="needs node")


def _kinds() -> dict:
    """What the file lays over each kind, read by running it against empty rows."""
    script = f"""
const fs = require("fs");
const creatures = new Proxy({{}}, {{ get: (t, k) => (t[k] ||= {{}}) }});
global.window = {{ AvatarKit: {{ NAME_MARK_CREATURES: creatures, NM_BUILDS: {{ small: ["x"] }} }} }};
eval(fs.readFileSync({json.dumps(str(JS / "avatars-kinds.js"))}, "utf8"));
const out = {{}};
for (const [kind, c] of Object.entries(creatures)) {{
  out[kind] = {{ ...c, outlined: window.AvatarKit.nmOutline(c, "") }};
}}
console.log(JSON.stringify(out));
"""
    run = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True)
    return json.loads(run.stdout)


@pytest.fixture(scope="module")
def kinds() -> dict:
    return _kinds()


def test_the_file_loads_with_the_companions() -> None:
    entries = (JS / "lazy-entries.js").read_text(encoding="utf-8")
    assert entries.index('"/js/avatars-wear.js"') < entries.index('"/js/avatars-kinds.js"')
    assert entries.index('"/js/avatars-kinds.js"') < entries.index('"/js/avatars-draw.js"')


@needs_node
def test_each_kind_named_has_a_shape_of_its_own(kinds) -> None:
    shapes = {name: json.dumps(kinds[name], sort_keys=True) for name in NAMED}
    assert len(set(shapes.values())) == len(NAMED)
    for name in NAMED:
        entry = kinds[name]
        assert entry.get("outlined") or entry.get("behind") or entry.get("legs"), name


@needs_node
def test_a_snake_has_a_coil_and_no_legs(kinds) -> None:
    snake = kinds["snake"]
    assert snake["shape"] == "coil" and snake["stand"] and not snake.get("legs")
    # One tail tip to hold things with; the other arm is drawn but unseen.
    assert snake["arm"]["hideLeft"] is True
    assert snake["tail"] is False


@needs_node
def test_a_pig_has_folded_ears_a_snout_side_tail_and_no_cat_ears(kinds) -> None:
    pig = kinds["pig"]
    assert pig["ears"] is None and pig["behind"] and pig["crest"] and pig["tailed"]


@needs_node
def test_a_crab_has_claws_as_hands_and_side_legs(kinds) -> None:
    crab = kinds["crab"]
    assert crab["hand"] and len(crab["legs"]) >= 3
    # The claw turns about itself, so a raised arm does not lay it over the face.
    assert set(crab["arm"]["big"]) == {"l", "r"}
    css = (ROOT / "frontend" / "css" / "characters-lazy.css").read_text(encoding="utf-8")
    assert ".nmb-arm-l.nmc-bigclaw" in css and ".nmb-arm-r.nmc-bigclaw" in css


@needs_node
def test_a_monkey_and_an_otter_differ_by_tail_and_body(kinds) -> None:
    monkey, otter = kinds["monkey"], kinds["otter"]
    for part in ("tailed", "behind", "outlined"):
        assert monkey.get(part) != otter.get(part), part


@needs_node
def test_every_outline_is_one_closed_path(kinds) -> None:
    for name, entry in kinds.items():
        outline = entry.get("outlined")
        if outline:
            assert outline.startswith("M") and outline.endswith("Z") and "undefined" not in outline, name


@needs_node
def test_octopus_and_kraken_have_tentacles_for_legs_and_arms(kinds) -> None:
    for name in ("octopus", "kraken"):
        entry = kinds[name]
        # Three a side (the left rows are mirrored), each drawn over its own line.
        assert len(entry["legs"]) >= 6, name
        assert entry["arm"]["l"].count("C") >= 2, name
    assert kinds["octopus"]["outline"] != kinds["kraken"]["outline"]


@needs_node
def test_a_shark_has_teeth_and_fins_and_a_sheep_wool_on_its_body(kinds) -> None:
    shark, sheep = kinds["shark"], kinds["sheep"]
    assert shark["noseArt"] and shark["behind"] and shark["stand"] and shark["tail"] is False
    assert len(sheep["marking"]) >= 6 and sheep["behind"]


@needs_node
def test_the_duck_bill_lies_under_the_mouth(kinds) -> None:
    # `noseArt` is painted after the mouth and hid every mood's; `facing` is painted before it.
    duck = kinds["duck"]
    assert duck["noseArt"] is None and duck["facing"] and duck["mouthY"]


@needs_node
def test_no_kind_reaches_far_outside_the_box(kinds) -> None:
    # The companion rests in its box plus a few px a side; parts further out overlap the neighbour.
    for name, entry in kinds.items():
        for key in ("behind", "crest", "tailed", "legs", "stand", "hand"):
            for row in entry.get(key) or []:
                d = row[0].lstrip("@")
                numbers = [float(n) for n in re.findall(r"-?\d+(?:\.\d+)?", d)]
                xs = numbers[:1] if d.startswith("o ") else numbers[0::2]
                assert all(-14 <= x <= 80 for x in xs), (name, key, d[:40])


def test_the_shine_follows_a_head_of_its_own_shape() -> None:
    """The round head's shine was drawn on every kind, so on a narrow head (duck, seal, turtle, snake) it hung beside it."""
    source = (JS / "avatars-kinds.js").read_text(encoding="utf-8")
    sheen = source[source.index("const nmSheen") : source.index("Object.assign(K, { nmCoat")]
    assert "d: bodyPath" in sheen
    body = (JS / "avatars-draw-body.js").read_text(encoding="utf-8")
    assert "K.nmSheen(ctx, torso)" in body and "M12 14 Q16 6 25 4" not in body


@needs_node
def test_a_claw_a_tail_and_a_long_arm_have_their_own_way_with_an_act(kinds) -> None:
    """Turned as a pair of arms is, a tentacle or a sloth's arm crossed the face, the snake's tail left its coil and the crab's
    claws lay over its eyes; and a mug hung in the middle of a long arm. Each says how far it turns and where it holds."""
    own = {name: kind["arm"] for name, kind in kinds.items() if "swing" in (kind.get("arm") or {})}
    assert {"crab", "snake", "octopus", "kraken", "sloth"} <= set(own)
    for name, arm in own.items():
        assert 0 < arm["swing"] < 1 and len(arm["grip"]) == 2, name
        # Held out beside the face, not over it: the head is 4 to 60 across.
        assert arm["grip"][0] > 60, name
    for name, kind in kinds.items():
        arm = kind.get("arm") or {}
        assert not (arm.get("big") or arm.get("hideLeft")) or "swing" in arm, name
    css = (ROOT / "frontend" / "css" / "characters-lazy.css").read_text(encoding="utf-8")
    assert ".nmb-arm-r.nmc-tailarm { transform-origin: 46px 82px; }" in css
    assert ".nmb-arm.nmc-ownswing {" in css and ".nmc-raised.nmc-ownswing" in css
    # Set only while an act holds the arms, so nothing stays half raised after it.
    assert "#nm-buddy#nm-buddy &.nmc-ownswing { transform: rotate(var(--nmd-a)); }" in (ROOT / "frontend" / "css" / "companion-doings-lazy.css").read_text(encoding="utf-8")
    wear = (JS / "avatars-wear.js").read_text(encoding="utf-8")
    holds = wear[wear.index("function nmHolds") : wear.index("const nmWingGrown")]
    assert "nmHandArt(ctx" in holds


def test_eyes_on_stalks_stay_on_them() -> None:
    """A tilting head slid a crab's eyes off its stalks, which are the body's."""
    assert "if (ctx.creature?.headClear) svg.dataset.nmLevel" in (JS / "avatars-draw-held.js").read_text(encoding="utf-8")
    css = (ROOT / "frontend" / "css" / "characters-lazy.css").read_text(encoding="utf-8")
    rule = css[css.index(".nm-char[data-nm-level] .nm-buddy-head {") :][:140]
    assert "rotate: none" in rule and "transform: none" in rule and "translate: none" in rule


def test_a_goggles_strap_is_cut_to_a_kinds_own_head() -> None:
    """The strap stuck out past both sides of a duck's narrow head."""
    wear = (JS / "avatars-wear.js").read_text(encoding="utf-8")
    strap = wear[wear.index("function nmStrap") :][:700]
    assert '"clip-path": `url(#${id("c")})`' in strap
    assert "K.nmStrap(ctx, g, eyes)" in (JS / "avatars-draw-face.js").read_text(encoding="utf-8")


def test_a_clip_margin_is_a_plain_length() -> None:
    """Chromium computes `overflow-clip-margin: calc(...)` without a box keyword as 0, and every spacing token is a calc: the focus
    ring of each control at the right edge of an Appearance fold was cut off."""
    for sheet in sorted((ROOT / "frontend" / "css").glob("*.css")):
        for value in re.findall(r"overflow-clip-margin:\s*([^;]+);", sheet.read_text(encoding="utf-8")):
            assert not re.match(r"calc\(|var\(--space-", value), f"{sheet.name}: {value}"


def test_the_desktop_window_draws_a_wide_figure_smaller_and_never_cuts_it() -> None:
    """The 112 by 152 window cut a cat's ears, a crab's claws and a shark's fin; the sweep is deskcompanion.js."""
    desk = (ROOT / "frontend" / "js" / "desk-companion.js").read_text(encoding="utf-8")
    draw = desk[desk.index("  function draw() {") : desk.index("// --- locked or open")]
    assert draw.index("replaceChildren(figure)") < draw.index("fitFigure(figure)")
    fit = desk[desk.index("async function fitFigure") : desk.index("  function draw() {")]
    assert "SIZES.rest" in fit and "Math.min(1," in fit


def test_no_two_functions_of_the_desktop_page_share_a_name() -> None:
    """The later of two wins without a word: a second `fit` left the first one never run."""
    desk = (ROOT / "frontend" / "js" / "desk-companion.js").read_text(encoding="utf-8")
    names = re.findall(r"^  (?:async )?function (\w+)\(", desk, re.M)
    assert len(names) == len(set(names)), sorted({n for n in names if names.count(n) > 1})


def test_a_frogs_eyes_are_in_the_bulges_on_its_head(kinds) -> None:
    frog = kinds["frog"]
    bulge = next(row[0] for row in frog["behind"] if row[0].startswith("o 14 "))
    _, x, y, r = bulge.split()[:4]
    off = ((32 - frog["eyeX"] - float(x)) ** 2 + (frog["eyeY"] - float(y)) ** 2) ** 0.5
    assert off + 4.4 <= float(r), "the whole eye, inside the bulge"


def test_a_genies_clothes_end_at_the_waist_and_the_tail_comes_out(kinds) -> None:
    assert kinds["genie"]["below"][0][1] == "base"
    wear = (JS / "avatars-wear.js").read_text(encoding="utf-8")
    assert "if (ctx.outfit) nmArt(ctx, clip, ctx.creature?.below, paint);" in wear


def test_a_face_on_a_dark_mask_or_a_screen_is_inked_in_light() -> None:
    wear = (JS / "avatars-wear.js").read_text(encoding="utf-8")
    assert "beast?.patches || beast?.bandit || creature?.glow" in wear
    face = (JS / "avatars-draw-face.js").read_text(encoding="utf-8")
    assert "const lidInk = K.nmFaceInk(ctx);" in face and "const lip = K.nmLipInk(creature, style);" in face
