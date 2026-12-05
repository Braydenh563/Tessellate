"""L-ui-modernisation-272: a `<sheet-host>` closed and opened again inside the sheet's exit fade came back blank.

The old sheet's `onGone` ran after the fade and hid the host, sending it home, though the new sheet held it (the quick
note sweep scored 1 of 10: after the first note the box was display none, so nothing typed reached it). `onGone` now
acts only for the sheet that is still the host's current one.

Reads source text because `<sheet-host>` timing (a fade, then `onGone`) needs a real browser clock; the text pins the guard a quick-note sweep measured.
"""

from __future__ import annotations

from pathlib import Path

SHELL = Path(__file__).resolve().parents[1] / "frontend" / "js" / "phone-shell.js"


def test_a_late_on_gone_leaves_a_reopened_host_alone() -> None:
    text = SHELL.read_text(encoding="utf-8")
    start = text.index('customElements.define("sheet-host"')
    block = text[start:][:1800]
    assert "const mine = (this._sheet = {});" in block
    gone = block[block.index("onGone: () => {"):][:200]
    assert "if (this._sheet !== mine) return;" in gone
    assert gone.index("if (this._sheet !== mine) return;") < gone.index("this.hidden = true;")
