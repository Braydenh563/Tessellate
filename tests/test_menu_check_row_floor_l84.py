"""Source text: a row's height is measured only in a running browser (the menus sweep); this pins the CSS rule that gives it.

L-general-84: a switch row in a menu takes the touch floor, as the button rows beside it do."""
import re
from tests._css_paths import FORMER_08, sheets

CSS = sheets(*FORMER_08)  # 08-consistency.css was dissolved (UI plan 13b)


def test_the_menu_switch_row_floor_includes_the_touch_target():
    """Source text: the switch row's floor is the max of the menu row height and the touch target."""
    m = re.search(r"\.doc-dock-menu-list \.doc-dock-menu-check,\s*\[data-doc-dock-submenu\] \.doc-dock-menu-check \{([^}]*)\}", CSS)
    assert m
    assert "min-height: max(var(--control-h-lg), var(--target-min));" in m.group(1)
