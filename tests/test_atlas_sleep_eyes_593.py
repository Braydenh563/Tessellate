"""Source text: the sweep (0 of 24 shut before, 24 of 24 after) is untracked, so the CSS rule that closes Atlas's eyes asleep is asserted here.

The nap fell outside the rule that hides the open eye, so Atlas napped with its eyes open; the
open eye is hidden (`--atl-open: 0`, `--atl-doze: 1`) rather than lidded, as the yawn's rule does.
"""
import re
from pathlib import Path

CSS = (Path(__file__).resolve().parents[1] / "frontend/css/characters-lazy.css").read_text()
ASLEEP = ".nmb-sleep, .nmb-act-nap, .nmb-act-lie"


def _block(selector_start: str) -> str:
    i = CSS.index(selector_start)
    return CSS[i : CSS.index("}", i)]


def test_asleep_atlas_hides_open_eye_and_drops_lids():
    block = _block(f"#nm-buddy:is({ASLEEP}) .nm-atlas {{")
    for decl in ("--atl-open: 0", "--atl-doze: 1", "--atl-px: 0px", "--atl-py: 0px"):
        assert decl in block, decl
    # Shut by hiding the open eye, as the yawn is: no lid value (test_atlas_lids_1301).
    assert "--atl-lid" not in block


def test_asleep_pupil_has_no_gaze():
    assert re.search(
        r"#nm-buddy:is\(\.nmb-attend, \.nmb-watch, \.nmb-sleep, \.nmb-act-nap, \.nmb-act-lie\) \.nm-atlas \.atl-pupil \{ --atl-px: 0px; --atl-py: 0px; --atl-lean-dir: 0; \}",
        CSS,
    )


def test_sleepy_mood_standing_keeps_open_eye_806():
    # L-general-806: after a nap the mood stays sleepy; a figure that is up must not stand with its eyes shut.
    i = CSS.index('#nm-buddy:not(:is(.nmb-sleep, .nmb-act-nap, .nmb-act-lie, .nmb-act-blanket, .nmb-act-cardnap, .nmb-act-yawn)) .nm-atlas[data-atlas-mood="sleepy"] {')
    block = CSS[i : CSS.index("}", i)]
    assert "--atl-open: 1" in block and "--atl-doze: 0" in block
