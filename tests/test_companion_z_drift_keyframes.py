"""Source text: the frontend has no JS runner here; companionemotes.js measures it live.

The sleeping companion's z's must reach full opacity mid-drift.

`nmb-z` lost its `30% { opacity: 1; }` stop when the rules moved into characters-lazy.css, so it ran 0 to 0 and the
three z's were never visible (`companionemotes.js`: z opacities [0,0,0] at 1.4 s asleep).
"""

from __future__ import annotations

import re
from pathlib import Path

CSS = (Path(__file__).resolve().parent.parent / "frontend" / "css" / "characters-lazy.css").read_text()


def test_nmb_z_keyframes_show_the_z():
    block = re.search(r"@keyframes nmb-z\s*\{(.*?)\n\}", CSS, re.S)
    assert block, "nmb-z keyframes missing"
    stops = re.findall(r"([\d%,\s]+)\{\s*opacity:\s*([\d.]+)", block.group(1))
    assert any(float(o) > 0.5 for _, o in stops), block.group(1)
