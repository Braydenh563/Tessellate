"""Source text: the behaviour needs a laid-out browser; measured there, the source is pinned here.

L-whiteboard-1585: the Format panel's switches sit in a label held to the 24 px target."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_snap_label_holds_the_target_floor():
    css = (ROOT / "frontend/css/06-timeline-dialogs.css").read_text()
    m = re.search(r"\n\.wb-snap-label \{([^}]*)\}", css)
    assert m and "min-height: var(--target-min)" in m.group(1)
