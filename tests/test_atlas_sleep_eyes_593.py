"""Source text: the sweep (0 of 24 shut before, 24 of 24 after) is untracked, so the CSS rule that closes Atlas's eyes asleep is asserted here.

The nap fell outside the rule that hides the open eye, so Atlas napped with its eyes open; the
generated faces' lid rule excludes `.atl-blink`, so the Atlas rule must carry its own lids.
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
    for decl in ("--atl-open: 0", "--atl-doze: 1", "--atl-lid: 1", "--atl-px: 0px", "--atl-py: 0px"):
        assert decl in block, decl


def test_asleep_pupil_has_no_gaze():
    assert re.search(
        r"#nm-buddy:is\(\.nmb-attend, \.nmb-watch, \.nmb-sleep, \.nmb-act-nap, \.nmb-act-lie\) \.nm-atlas \.atl-pupil \{ --atl-px: 0px; --atl-py: 0px; --atl-lean-dir: 0; \}",
        CSS,
    )
