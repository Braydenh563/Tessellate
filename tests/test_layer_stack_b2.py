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


def _js_layer(name: str, var: str) -> int:
    """A layer obj-drag.js writes inline, resolved through the token block."""
    js = (CSS_DIR.parent / "js" / name).read_text(encoding="utf-8")
    found = re.search(rf'{var}\.style\.zIndex = "([^"]+)"', js)
    assert found, f"{name}: no {var}.style.zIndex"
    return resolve_z(None, found.group(1))


def test_the_confirm_tier_sits_over_the_palette_and_the_find_bar():
    """B2 item 2: the confirm (2100) and the password prompt (1045, under the
    palette's 2000) are one tier over the palette, so a password asked for
    from the palette is drawn over it; the find bar and the tour stay under."""
    confirm = z_of(".modal-overlay.confirm-overlay")
    assert confirm == z_of(".lock-overlay.lock-prompt")
    assert confirm > z_of(".command-palette-overlay") == z_of(".finder-overlay")
    assert z_of(".command-palette-overlay") > z_of("#global-find-bar")


def test_the_menu_tier_is_over_every_dialog_and_the_toast_over_every_menu():
    """B2 items 1 and 2: a menu opened from a dialog or the palette is drawn
    over it (the HUD was 1100, under the palette); the toast clears every
    menu, so a sheet opened from one (opener + 1) does not hide it."""
    help_, caret = z_of(".help-popover"), z_of(".doc-complete-list")
    escaped = z_of(".action-menu.action-menu-escaped")
    pointer, hud = z_of(".pointer-menu-host"), z_of(".hud")
    assert z_of(".modal-overlay.confirm-overlay") < help_ == caret == z_of(".doc-suggest-menu")
    assert help_ < escaped == z_of(".editor-menu") == z_of(".tag-suggest") < pointer == hud
    assert z_of("#toast-box") == pointer + 2


def test_the_lock_tier_is_the_top_and_the_splash_its_top():
    """B2 item 5: the boot splash (3000) is drawn over everything while it
    shows; the chord guide and the drag ghost and its grip sit just under it,
    over every menu and the toast."""
    splash, chord = z_of(".boot-splash"), z_of(".chord-guide")
    ghost, grip = _js_layer("obj-drag.js", "ghost"), _js_layer("obj-drag.js", "node")  # the grip is `node` in obj-drag.js now
    assert z_of("#toast-box") < chord <= grip < ghost < splash
    assert chord == grip


def test_ctrl_k_palette_opens_over_every_panel_and_dialog():
    """L-general-881: `#palette-overlay` sat at the panel layer (42) under Find
    anything (63) and Settings, and took focus there unseen. It is now the
    finder's tier (drawn later in the page, so over it) and under the confirm."""
    pal = z_of("#palette-overlay")
    assert pal == z_of(".finder-overlay")
    assert pal > z_of(".modal-overlay")
    assert pal < z_of(".modal-overlay.confirm-overlay")
