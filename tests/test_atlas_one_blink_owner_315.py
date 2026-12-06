"""Source text: the blink is a CSS animation and a JS timer racing on one lid; which system owns the lid is a rule in the stylesheet and the line driver, and a frame capture cannot tell the two owners apart.

L-ui-modernisation-315: one blink system owns Atlas's eyes.

Atlas closes an eye by its lid (`.atl-lid`, atlas-parts.js) and the lids layer.
A scale or squash on the `.nm-blinks.atl-blink` group as well left a sliver of
open eye showing under the lid, so every shared scale rule and the idle blink
act skip `.atl-blink`.
"""

import re
from pathlib import Path
from tests._app_js import frontend_text

CSS = (Path(__file__).resolve().parents[1] / "frontend" / "css" / "characters-lazy.css").read_text()
LINES = frontend_text("avatars-lines.js")


def test_no_shared_rule_scales_or_animates_the_atlas_blink_group():
    rules = re.findall(r"^\s*&?([^{}\n@/*][^{}\n]*\.nm-blinks[^{}\n]*)\{([^}]*)\}", CSS, re.M)
    shared = [sel for sel, body in rules
              if re.search(r"\b(scale|animation)\s*:", body) and re.search(r"nmb-(act-blink|act-yawn|act-sloth|night|drowsy|sleep|groggy)", sel)]
    assert len(shared) >= 6, shared
    assert [s for s in shared if ":not(.atl-blink)" not in s] == []


def test_idle_blink_act_drives_the_lid_for_atlas():
    act = LINES[LINES.index('act === "blink"'):]
    act = act[: act.index('act === "look"')]
    assert 'classList.contains("atl-blink")' in act
    assert 'grp.querySelector(".atl-lid")' in act
