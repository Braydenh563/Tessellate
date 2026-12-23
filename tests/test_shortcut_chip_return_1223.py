"""Back from a shortcut's row returns the focus to the chip that opened it (L-ui-modernisation-3040)."""

import re
import subprocess

from tests._app_js import frontend_text


def test_back_from_the_row_focuses_the_chip():
    src = frontend_text("shortcut-fixed.js")
    body = re.search(r"^( *)function returnToChip\(.*?^\1\}$", src, re.M | re.S)
    assert body, "openShortcutRow keeps no way back to the chip"
    script = body.group(0) + """
    const listeners = new Set();
    const document = { addEventListener: (_, f) => listeners.add(f), removeEventListener: (_, f) => listeners.delete(f) };
    global.setTimeout = (f) => f();
    const fold = { open: false, parentElement: { closest: () => null } };
    let shown = false, focused = 0;
    const chip = { getClientRects: () => (shown ? [1] : []), closest: () => (fold.open ? null : fold), focus: () => focused++ };
    returnToChip(chip);
    [...listeners].forEach((f) => f());
    if (focused) throw new Error("focused while its pane was away");
    shown = true;
    [...listeners].forEach((f) => f());
    if (focused !== 1 || !fold.open || listeners.size) throw new Error("not returned once");
    """
    subprocess.run(["node", "-e", script], check=True)
    assert "openShortcutRow(chip.dataset.keys, chip)" in frontend_text("settings-wiring.js")
