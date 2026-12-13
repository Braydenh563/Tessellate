"""Source text: the heights and scroll behaviour are measured by the sweeps, so these read the CSS and JS that cause them. L-general-84: phone menu findings (menus.js WIDTHS=390 THEME=dark)."""
from pathlib import Path

from tests._css_paths import FORMER_08, sheets

ROOT = Path(__file__).resolve().parents[1]
CONSISTENCY = sheets(*FORMER_08)  # 08-consistency.css was dissolved (UI plan 13b)


def _rule(css: str, selector_start: str) -> str:
    i = css.index(selector_start)
    return css[i : css.index("}", i)]


def test_a_dock_menu_switch_row_keeps_the_phone_row_height() -> None:
    # The Vim keys row in a document's More menu measured 34.5px at 390 while
    # its neighbours were 44: the switch row's own rule set min-height after
    # the phone's `--target-min` rule at equal specificity, and won. The base
    # branch's fix (test_menu_check_row_floor_l84) puts the touch floor on the
    # row itself, so the intent moved from "no height" to "the floor is there".
    rule = _rule(CONSISTENCY, ".doc-dock-menu-list .doc-dock-menu-check,\n[data-doc-dock-submenu] .doc-dock-menu-check {")
    assert "var(--target-min)" in rule, rule


def test_an_escaped_menu_too_tall_for_either_side_scrolls_beside_its_opener() -> None:
    # Settings > Logs' "Sort and view" at 390x844: the list wanted more than
    # the room below (y 330) or above (y 278) its opener, and the fallback
    # pinned it to the foot at top 157, over the opener (282 to 326). It takes
    # the larger side now, capped to that room and scrolled. Mechanism moved to
    # the base's one rule (`menuSidePlan`); the intent is unchanged.
    js = (ROOT / "frontend" / "js" / "menus.js").read_text(encoding="utf-8")
    body = js[js.index("function placeEscapedMenu(menu, opener) {") : js.index("function escapeMenuIfClipped(")]
    assert "menuSidePlan(box.height, anchor, 4, margin)" in body, body[-900:]
    # The merge kept L-general-72's shape: this branch only runs when neither side fits, so it always scrolls
    # (tests/test_escaped_menu_side_1122.py reads the same line).
    assert 'menu.style.overflowY = "auto";' in body
