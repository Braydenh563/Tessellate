"""Source text: the rig's choice of arm shape runs in an animation frame the suite cannot drive without a browser; the shapes themselves run in node.

L-general-8500: moods are told apart by the pose. Each mood with a gesture of its own draws the arms to it from the
look's own shoulder, so two hanging arms turned a few degrees are no longer the whole difference between them.
"""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

GEO = Path("frontend/js/atlas-geo.js")
pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="needs node")


def _poses() -> dict:
    script = GEO.read_text(encoding="utf-8") + """
const rig = (x) => ({ segs: [[x, 41, 0, 0, 0, 0, x, 50], [x, 50, 0, 0, 0, 0, x, 58]], width: null, hand: null });
const out = {};
for (const mood of Object.keys(ATLAS_MOODS)) {
  out[mood] = ["r", "l"].map((side) => atlasPoseGeo(rig(side === "r" ? 36 : 26), mood, side)?.segs ?? null);
}
process.stdout.write(JSON.stringify(out));
"""
    return json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout)


def test_each_gesture_starts_at_the_shoulder_and_ends_somewhere_of_its_own():
    poses = _poses()
    for mood in ("love", "shy", "worried", "proud", "determined", "laughing", "miffed", "smirk"):
        assert any(poses[mood]), mood
    for mood, (right, left) in poses.items():
        for segs, shoulder in ((right, 36), (left, 26)):
            if segs:
                upper, fore = segs
                assert upper[0] == shoulder and upper[1] == 41, mood
                assert upper[6:] == fore[:2], (mood, "the arm is one stem through the elbow")
    stances = {}
    for mood, pair in poses.items():
        if any(pair):
            wrists = tuple(tuple(round(v, 1) for v in s[1][6:]) if s else None for s in pair)
            assert wrists not in stances, (mood, stances.get(wrists))
            stances[wrists] = mood


def test_a_mood_change_redraws_the_arms_and_an_act_takes_them_back():
    atlas = Path("frontend/js/atlas.js").read_text(encoding="utf-8")
    motion = Path("frontend/js/atlas-motion.js").read_text(encoding="utf-8")
    assert "atlasPoseArms(box || svg, next);" in atlas
    assert "const geo = arm.pose && !toss && !arm.running.size && Math.abs(shT) < 8 ? arm.pose : arm.geo;" in motion
