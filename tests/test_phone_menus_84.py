"""L-general-84: phone menu findings (menus.js WIDTHS=390 THEME=dark)."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONSISTENCY = (ROOT / "frontend" / "css" / "08-consistency.css").read_text(encoding="utf-8")


def _rule(css: str, selector_start: str) -> str:
    i = css.index(selector_start)
    return css[i : css.index("}", i)]


def test_a_dock_menu_switch_row_keeps_the_phone_row_height() -> None:
    # The Vim keys row in a document's More menu measured 34.5px at 390 while
    # its neighbours were 44: the switch row's own rule set min-height after
    # the phone's `--target-min` rule at equal specificity, and won. Its
    # height comes from the menu row's rule, which the phone raises. #327 landed the
    # same fix as the touch floor on the row itself (test_menu_check_row_floor_l84.py),
    # so the stated intent, a 44px row at 390, is kept and the mechanism is that one.
    rule = _rule(CONSISTENCY, ".doc-dock-menu-list .doc-dock-menu-check,\n[data-doc-dock-submenu] .doc-dock-menu-check {")
    assert "min-height: max(var(--control-h-lg), var(--target-min));" in rule, rule


def test_an_escaped_menu_too_tall_for_either_side_scrolls_beside_its_opener() -> None:
    # Settings > Logs' "Sort and view" at 390x844: the list wanted more than
    # the room below (y 330) or above (y 278) its opener, and the fallback
    # pinned it to the foot at top 157, over the opener (282 to 326). It takes
    # the larger side now, capped to that room and scrolled, as `place()` does.
    js = (ROOT / "frontend" / "js" / "menus.js").read_text(encoding="utf-8")
    body = js[js.index("function placeEscapedMenu(menu, opener) {") : js.index("function escapeMenuIfClipped(")]
    assert "const takeBelow = below >= overhead;" in body, body[-900:]
    assert 'menu.style.overflowY = "auto";' in body
