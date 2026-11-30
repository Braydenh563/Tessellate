"""Source text: stacking order is resolved from the CSS rules and token block because a headless pairwise elementFromPoint check per layer is a browser sweep (scratchpad), not a unit test.

Stage B2 of the layer scale (docs/DESIGN.md, Layers; LEDGER L-ui-modernisation-225):
the deliberate order changes, asserted as the computed numbers the browser draws at.

Each test reads the rule that sets the layer and resolves it through the token
block (`tests/_layers.py`), so it says what a person sees (A is drawn over B)
whatever the layer is spelled as. Browser numbers: `scratchpad` sweep in the
commit messages (computed z-index and `elementFromPoint` on a pair of probes).
"""

from __future__ import annotations

import re

from tests._css_paths import CSS_DIR
from tests._layers import Z_DECL, resolve_z


def z_of(selector: str) -> int:
    """The z-index of the first rule whose selector list holds `selector` exactly."""
    for path in sorted(CSS_DIR.glob("*.css")):
        text = re.sub(r"/\*.*?\*/", "", path.read_text(encoding="utf-8"), flags=re.S)
        for m in re.finditer(r"([^{}@;]+)\{([^{}]*)\}", text):
            sels = [s.strip() for s in m.group(1).split(",")]
            if selector in sels and Z_DECL.search(m.group(2)):
                return resolve_z(None, Z_DECL.findall(m.group(2))[-1])
    raise AssertionError(f"no z-index rule for {selector}")


def test_the_table_full_view_sits_beside_the_lightbox():
    """B2 item 3: it drew at 2400, over the confirm (2100) and the lightbox, so a
    confirm opened from inside it opened behind it. Now one step with the lightbox
    (sheet + 2), under the palette and the confirm."""
    full = z_of(".md-table-block.is-full")
    assert full == z_of(".lightbox")
    assert full < z_of(".modal-overlay.confirm-overlay")
    assert full < z_of(".command-palette-overlay")
def test_the_laser_clears_the_board_full_screen_and_no_more():
    """B2 item 4: 2000, with the palette, though it only has to clear the board's
    full screen (it never takes the pointer)."""
    laser = z_of(".wb-laser-layer")
    assert laser == z_of("#library-view-whiteboard.wb-fullscreen") + 1
    assert laser < z_of(".lightbox")
