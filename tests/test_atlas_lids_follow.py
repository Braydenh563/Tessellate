"""Source text: the lid drift is a sub-pixel timing effect of CSS transitions and a JS spring in a browser, measured by a held-blink Playwright probe; here the rules and the hook that keep it are read.

Owner 2026-12-07: "some of female atlas's potentially male atlas's blinks look off centred to the
right and not actually properly on the eyes". Measured live (Playwright, a blink frame held mid-way,
the lids' and the eye's screen x compared, the companion's lean flipped under it): the head's
`transform` eases over three slow steps in the companion while the lids' root snapped to each new
lean, so a lean changing during a blink left the lids 5.3 to 5.8px off the eyes at 60ms, 2.0 to 3.1px at
300ms (an eye is 7px wide). With the lids easing the same transform on the same timing, the same run
reads 0.0 to 0.4px. The steady state was already exact (the two eye matrices match)."""

from __future__ import annotations

import re
from pathlib import Path

CSS = (Path(__file__).resolve().parents[1] / "frontend/css/characters-lazy.css").read_text(encoding="utf-8")


def _rule(selector: str) -> str:
    m = re.search(re.escape(selector) + r"\s*\{([^}]*)\}", CSS)
    assert m, selector
    return m.group(1)


def test_lids_ease_transform_with_the_head():
    head = re.search(
        r"#nm-buddy \.nm-atlas \.atl-head,[^{]*\{\s*transition:\s*([^;]*);", CSS
    )
    assert head, "the companion's head transition moved"
    lids = _rule("#nm-buddy .nm-atlas.atl-layer-lids .atl-head")
    assert re.search(r"transform\s+" + re.escape(head.group(1).split("transform", 1)[1].strip()), lids), (
        "the lids' root must ease `transform` on the head's own timing, or a lean during a blink drifts them off the eyes"
    )
    assert "rotate" in lids


def test_hidden_lids_still_take_their_place_at_once():
    assert re.search(r"\.atl-layer-lids:not\(\.atl-blinking, \.atl-blinking-slow\)[^{]*\{ transition: none; \}", CSS)


def test_hidden_lids_pose_trails_the_body_lean_as_the_body_does():
    """L-general-1779: an act's keyframes move `--atl-lean` every frame and the body's `.atl-pose` eases after it, so
    hidden lids whose pose snapped to the lean blinked 10 px off in pushups, 6 in dance, 7 in sneeze, 18 in skyfloat
    (Playwright, eye centres through getScreenCTM, against the stand baseline); with the pose easing as the body's,
    1.5 px or under."""
    m = re.search(r"\.atl-layer-lids:not\(\.atl-blinking, \.atl-blinking-slow\) (\S+) \{ transition: none; \}", CSS)
    assert m and m.group(1) == "*:not(.atl-pose)", "the hidden lids' pose must keep the body's easing"


def test_head_lag_spring_ends_a_running_blink():
    """The lag's rotate turns the head and hair layers only, never the lids' root: a blink already running when the
    spring starts left the lids up to 7px off the eyes (L-ui-modernisation-393, 3 of 36 samples)."""
    js = (Path(__file__).resolve().parents[1] / "frontend/js/atlas-motion.js").read_text(encoding="utf-8")
    body = js.split("function atlasRigHead(", 1)[1].split("\n  }\n", 1)[0]
    assert "if (busy) rig.box.atlasBlinkEnd?.();" in body
    assert "box.atlasBlinkEnd = end;" in js


def test_lids_do_not_turn_with_the_look():
    """Atlas's head takes no `--nmb-hx` turn (the `.nm-char` rule never reaches its `.nm-buddy-head`), yet the lids turned
    5deg a unit on their own ease: a blink as the attend state began sat 2.3px off the eyes for 300ms
    (L-ui-modernisation-394). Measured with the lean flipped under a held blink frame, classic look: worst |dx| 1.9px in
    10 of 10 runs before, 0.85px in 14 of 14 after (0.8px is the held frame's own offset)."""
    assert not re.search(r"atl-layer-lids\s*\{[^}]*rotate:\s*calc\(var\(--nmb-hx\)", CSS)
    js = (Path(__file__).resolve().parents[1] / "frontend/js/avatars-act.js").read_text(encoding="utf-8")
    assert '"--nmb-hx": ".nm-char .nm-buddy-head",' in js
