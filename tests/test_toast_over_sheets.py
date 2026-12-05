"""A toast fired from a phone sheet is drawn over it (GRAPH_PLAN, built after
KG1 to KG9).

`openSheet` puts a sheet one layer above whatever it was opened from, so a
sheet opened from a menu (2550) or the table view (2400) is drawn at 2551 or
above, and `#toast-box` at 1050 was behind it: the confirmation of the thing
done in the sheet was never seen. Measured at 390x844 with
`scratchpad/ui-sweeps/toastsheet.js` (`elementFromPoint` at the toast's
centre): covered when the opener sat at 1050 or higher.

The browser half is that script; this is the lint that keeps the number above
the highest layer a sheet can be opened from and below the boot splash.
"""

from __future__ import annotations

import re
from pathlib import Path

from tests._css_paths import FORMER_10, sheets

CSS = Path(__file__).resolve().parents[1] / "frontend" / "css"

#: The highest fixed layer a sheet is opened from (the pointer-anchored menu
#: host, `.pointer-menu-host` in 02-chat-graph.css) and the first layer a toast must
#: not reach (the boot splash). Read through the token block since stage B2
#: (L-ui-modernisation-262) put them on `--layer-menu` and `--layer-lock`.
def _z(selector: str) -> int:
    from tests.test_layer_stack_b2 import z_of

    return z_of(selector)


def test_the_phone_toast_box_is_above_every_layer_a_sheet_opens_from():
    """The phone no longer needs its own number: the toast's one layer (menu + 2)
    clears a sheet opened from the highest opener (opener + 1)."""
    text = sheets(*FORMER_10)
    for block in re.finditer(r"@media \(max-width: 599\.98px\) \{(.*?)\n\}\n", text, re.S):
        for body in re.findall(r"#toast-box\s*\{([^}]*)\}", block.group(1)):
            assert "z-index" not in body, "one toast layer for every width"
    assert _z(".pointer-menu-host") + 1 < _z("#toast-box") < _z(".boot-splash")


def test_the_named_layers_are_still_where_this_test_says():
    """The pointer host is the top of the menu tier and the splash the top of all."""
    host = _z(".pointer-menu-host")
    for menu in (".help-popover", ".action-menu.action-menu-escaped", ".editor-menu", ".hud"):
        assert _z(menu) <= host, menu
    assert _z(".boot-splash") > _z(".chord-guide")
