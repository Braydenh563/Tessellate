"""Source text: the hop durations are CSS and JS values that only a browser animates, so the test pins the viewer rule that scales them.

L137: in the large view the visiting companion is drawn at 2.2x, so a body
move written in px (nmb-hop's 14px lift) travels 2.2x as far in the same time,
the head moving 2.2x faster than at rest. The viewer scope lengthens each
hop-family duration by the scale, so the speed matches the resting figure."""
import re
from pathlib import Path

#: The rules moved to atlas-lazy.css (the boot CSS budget); the intent is unchanged.
ROOT = Path(__file__).resolve().parents[1]
CSS = (ROOT / "frontend/css/atlas-lazy.css").read_text()
ACTS = (ROOT / "frontend/css/characters-lazy.css").read_text()
#: The motion guard that scopes every act rule (characters-lazy.css); without it the act's own
#: `animation` shorthand, at (1,5,0), beat the viewer's (1,3,0) and the hop ran at rest speed at
#: 2.2x (L-world-class-881, atlas669-clicks.js acts-float-f: a 7.8px step a frame at the apex).
GUARD = ':root:not([data-avatar-motion="off"]):is(:not([data-motion="reduced"]), [data-buddy-motion="full"]) '

SCALE = 2.2
BASE = {"hop": 0.75, "cheer": 0.65, "wave2": 0.75, "carry": 0.75}


def _scope_rule(selector_fragment):
    m = re.search(re.escape(GUARD) + r"\.nm-viewer-figure > #nm-buddy:is\([^)]*" + re.escape(selector_fragment) + r"[^)]*\)(?::not\([^)]*\))? \.nm-buddy-char \{([^}]*)\}", CSS)
    assert m, selector_fragment
    return m.group(1)


def _seconds(decl):
    return float(re.search(r"animation-duration:\s*([\d.]+)s", decl).group(1))


def test_hop_family_is_slowed_by_the_scale_in_the_large_view():
    assert _seconds(_scope_rule(".nmb-act-hop")) >= BASE["hop"] * SCALE - 0.01
    assert _seconds(_scope_rule(".nmb-act-cheer")) >= BASE["cheer"] * SCALE - 0.01
    assert _seconds(_scope_rule(".nmb-act-carry")) >= BASE["carry"] * SCALE - 0.01
    assert _seconds(_scope_rule('.nmb-act-wave[data-variant="2"]')) >= BASE["wave2"] * SCALE - 0.01


def test_viewer_rules_carry_the_act_rules_guard():
    """The act rules sit under GUARD; the viewer's must too, or they lose on specificity."""
    assert GUARD + "#nm-buddy {" in ACTS
    assert CSS.count(GUARD + ".nm-viewer-figure > #nm-buddy:is(") >= 2


def _bezier(frame):
    m = re.search(r"@keyframes nmb-hop \{.*?" + re.escape(frame) + r" \{[^}]*animation-timing-function: cubic-bezier\(([^)]*)\)", ACTS, re.S)
    assert m, frame
    return [float(v) for v in m.group(1).split(",")]


def test_hop_rests_at_its_top():
    """L-world-class-881: the lift ends and the fall starts at zero speed; an ease-out on the fall
    began it at four times its mean speed, a 5px step in one frame at the apex."""
    x1, y1, x2, y2 = _bezier("18%")
    assert y2 == 1 and x2 < 1  # the lift arrives at rest
    assert y1 / x1 <= 2.0  # and leaves the crouch at most twice its mean speed
    x1, y1, x2, y2 = _bezier("48%")
    assert y1 == 0 and x1 > 0  # the fall leaves the top at rest
    assert (1 - y2) / (1 - x2) <= 2.0  # and lands at most twice its mean speed
