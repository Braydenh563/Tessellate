"""L-general-84: a switch row in a menu takes the touch floor, as the button rows beside it do."""
import re
from pathlib import Path

CSS = (Path(__file__).resolve().parent.parent / "frontend" / "css" / "08-consistency.css").read_text()


def test_the_menu_switch_row_floor_includes_the_touch_target():
    m = re.search(r"\.doc-dock-menu-list \.doc-dock-menu-check,\s*\[data-doc-dock-submenu\] \.doc-dock-menu-check \{([^}]*)\}", CSS)
    assert m
    assert "min-height: max(var(--control-h-lg), var(--target-min));" in m.group(1)
