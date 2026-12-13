"""Source text: the sweeps' boot corrects the saved theme and font inside the app's own quiet window.

CI's deepflows SHARD=6 failed `note @390 light` with `page.click: Timeout 8000ms exceeded`: an earlier dark run had
left the theme saved on the server, boot corrected it with `applyThemeChoice`, and settings history raised
"Theme: dark to light" with an Undo (10 s) over the bottom of a 390 window. Measured with the call log, the
`.toast-actions` row intercepted pointer events at Save (736 to 772px; the toast 683 to 796px, 371px wide).
`settingsLook.quiet` is the window the Appearance buttons use to keep their own toast; with it set, no toast."""

from __future__ import annotations

from pathlib import Path

LIB = Path(__file__).resolve().parents[1] / "scratchpad" / "ui-sweeps" / "lib.js"


def test_boot_look_corrections_are_quiet() -> None:
    text = LIB.read_text(encoding="utf8")
    theme = text.split("applyThemeChoice(t);")[0].rsplit("page.evaluate", 1)[1]
    assert "settingsLook.quiet = Date.now() + 5000" in theme
    font = text.split("applyAppearance();")[0].rsplit("page.evaluate", 1)[1]
    assert "settingsLook.quiet = Date.now() + 5000" in font
