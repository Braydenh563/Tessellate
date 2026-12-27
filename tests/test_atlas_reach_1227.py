"""Source text: the levelling row reads the rig, whose frame needs a browser.

Atlas's hand arrives where the act needs it (L-general-8500): the cup and the biscuit at the mouth, the hand at the nose,
the crown, over the eyes, both arms round himself. The rig's own functions run in node, from its shipped tables."""
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

JS = Path(__file__).resolve().parents[1] / "frontend" / "js"
MOTION = (JS / "atlas-motion.js").read_text(encoding="utf-8")
GEO = (JS / "atlas-geo.js").read_text(encoding="utf-8")


def _cut(src: str, start: str, end: str) -> str:
    at = src.index(start)
    return src[at:src.index(end, at) + len(end)]


@pytest.fixture(scope="module")
def ran() -> dict:
    script = "\n".join([
        "const atlasRigFrame = () => {};",
        _cut(GEO, "const ATLAS_MOOD_ARMS = {", "\n};"),
        _cut(GEO, "function atlasPoseGeo(", "\n}"),
        _cut(GEO, "atlasPoseGeo.shapes = {", "\n};"),
        _cut(GEO, "atlasPoseGeo.mix = function atlasMixGeo(", "\n};"),
        _cut(MOTION, "  atlasRigFrame.reaches = {", "\n  };"),
        _cut(MOTION, "  atlasRigFrame.reaching = ", ";\n"),
        _cut(MOTION, "  atlasRigFrame.reach = (", "\n  };"),
        _cut(MOTION, "  atlasRigFrame.inFront = (", "\n  };"),
        """
const S = { r: [38, 42], l: [24, 42] };
const rest = (side) => ({ segs: [[...S[side], 1, 1, 2, 2, 44, 50], [44, 50, 3, 3, 4, 4, 46, 58]], width: 1, hand: 1 });
const on = (act) => ({ classList: { contains: (c) => c === `nmb-act-${act}` } });
const arm = (side) => ({ side, sgn: side === "r" ? 1 : -1, geo: rest(side), j: { sh: { x: 0 } }, reach: { act: null, k: 0, geo: null, at: -1 },
  ends: Object.fromEntries(Object.entries(atlasRigFrame.reaches).map(([a, [like]]) => [a, atlasPoseGeo(rest(side), like, side)])) });
const out = {};
for (const [act, [, full]] of Object.entries(atlasRigFrame.reaches)) {
  const a = arm("r"), ks = [];
  a.j.sh.x = -full;
  for (let i = 0; i < 30; i++) ks.push(atlasRigFrame.reach(a, on(act), 0.024, true));
  const there = a.reach.geo.segs[1].slice(-2), still = a.reach.moving;
  const front = atlasRigFrame.inFront({ arms: [a] }, on(act));
  //: Another act takes the arm: let go, a bit at a time.
  const off = [];
  for (let i = 0; i < 30; i++) off.push(atlasRigFrame.reach(a, on("cheer"), 0.024, true));
  out[act] = { ks, there, still, front, off, after: atlasRigFrame.inFront({ arms: [a] }, on("cheer")) };
}
const quiet = arm("r");
quiet.j.sh.x = -106;
out.quiet = atlasRigFrame.reach(quiet, on("tea"), 0, false);
const other = arm("l");
other.j.sh.x = 106;
out.left = atlasRigFrame.reach(other, on("tea"), 0.1, true);
out.hide = atlasRigFrame.inFront({ arms: [] }, on("hide"));
console.log(JSON.stringify(out));
"""])
    run = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30)
    assert run.returncode == 0, run.stderr
    return json.loads(run.stdout)


#: The face's own points, read from the drawing: a hand within `far` of its mark has arrived.
def _face(name: str) -> tuple[float, float]:
    x, y = re.search(rf"^  {name}: \[+([\d.]+), ([\d.]+)", GEO, re.M).groups()
    return float(x), float(y)


@pytest.mark.parametrize("act,mark,far", [("tea", "mouth", 5), ("snack", "mouth", 5), ("sneeze", "mouth", 3), ("facepalm", "eyes", 3)])
def test_the_hand_arrives(ran, act, mark, far):
    (x, y), (mx, my) = ran[act]["there"], _face(mark)
    assert ((x - mx) ** 2 + (y - my) ** 2) ** 0.5 <= far
    assert ran[act]["front"] == "r", "the arm is drawn under the head, so its copy goes over the face"


def test_a_scratch_reaches_the_crown_and_a_hug_goes_round(ran):
    assert ran["scratch"]["there"][1] < _face("eyes")[1] - 6
    assert ran["hug"]["there"][0] < 31, "past the body's middle"
    assert ran["hug"]["front"] == "", "a hug is under the chin, not over the face"


def test_an_eye_is_rubbed_and_the_spoon_the_ring_and_the_needles_come_to_the_front(ran):
    assert abs(ran["rubeyes"]["there"][0] - 37.6) < 1.5 and abs(ran["rubeyes"]["there"][1] - 27) < 2.5
    body = (JS / "atlas-body.js").read_text(encoding="utf-8")
    mx, my = _face("mouth")
    for act, held, cx in (("dinner", "spoon", r"cx: (-?[\d.]+), cy: (-?[\d.]+), rx: 1.7"), ("bubbles", "wand", r"atl-ds-ring\", cx: (-?[\d.]+), cy: (-?[\d.]+)")):
        tip = [float(v) for v in re.search(cx, body).groups()]
        x, y = ran[act]["there"]
        assert abs(x + tip[0] - mx) < 3 and abs(y + tip[1] - my) < 5, (act, held)
    assert ran["knit"]["there"][0] < 40 and ran["knit"]["front"] == ""


def test_it_moves_there_and_lets_go_without_a_jump(ran):
    for act in ("tea", "snack", "scratch", "facepalm", "sneeze", "hug", "rubeyes", "dinner", "bubbles", "knit"):
        got = ran[act]
        steps = [b - a for a, b in zip([0, *got["ks"]], got["ks"])]
        assert got["ks"][-1] == 1 and not got["still"] and max(steps) <= 0.121, act
        gone = [a - b for a, b in zip([1, *got["off"]], got["off"])]
        assert got["off"][-1] == 0 and max(gone) <= 0.121 and got["after"] == "", act


def test_reduced_motion_is_there_at_once_and_the_other_hand_stays(ran):
    assert ran["quiet"] == 1 and ran["left"] == 0 and ran["hide"] == "lr"


def test_every_reach_is_an_act_with_a_place_to_arrive():
    acts = "".join(p.read_text(encoding="utf-8") for p in JS.glob("avatars-acts.js"))
    for act, like in re.findall(r'(\w+): \["(\w+)", -?\d+, (?:true|false)(?:, \d+)?\]', _cut(MOTION, "atlasRigFrame.reaches = {", "};")):
        assert re.search(rf"^    {act}: \{{ ms:", acts, re.M), act
        assert re.search(rf"\b{like}: \[\"", GEO), like


def test_what_the_hand_holds_is_kept_level_by_the_rig():
    """Measured on the drawn strip: the spoon swung 60 degrees out on its way up while the CSS's turn led the sprung arm."""
    frame = MOTION.split("arm.reach.spin = ", 1)[1].split(";", 1)[0]
    assert frame == "arm.reach.on ? ang - sh - bend - wrist : 0"
    assert "atlasArmHand(geo, bend, wrist, arm.geo, spin)" in MOTION


def test_the_line_round_an_arm_over_the_face_comes_with_the_hand():
    """The arm is the face's own blue: a facepalm was shut eyes and no hand; a line drawn on the way up was a loose stub."""
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    script = "const atlasRigFrame = {};\n" + _cut(MOTION, "  atlasRigFrame.lineOf = ", ";\n") + (
        "const at = (on, k) => atlasRigFrame.lineOf({ on, k });"
        "console.log(JSON.stringify([at(true, 0), at(true, 0.5), at(true, 1), at(false, 0.8), at(false, 0), atlasRigFrame.lineOf(undefined)]));"
    )
    got = json.loads(subprocess.run([node, "-"], input=script, capture_output=True, text=True, check=True).stdout)
    assert got == ["0.00", "0.00", "0.70", "0.35", "", ""]
