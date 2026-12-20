"""Source text: a forced style pass is a timing cost no unit test observes; the shape that avoids it is pinned here.

L-general-1106 and L-general-1110: closing Settings left the page dirty (the dialog hidden, `uiSettlingUntil` set only on open), so the
companion's morph step (`rest.sync`'s `getAnimations`, a style flush of the whole page) and its wake paid the restyle inside a timer:
105ms forced at 4x on the Dashboard, 43 max on the wake. Every other companion read already waits out `uiSettlingUntil` (INBOX 1560, 1575).
"""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "frontend" / "js"
SETTINGS = (JS / "settings.js").read_text(encoding="utf-8")
MORPH = (JS / "atlas-morph.js").read_text(encoding="utf-8")


def test_closing_settings_marks_the_page_as_arriving_like_opening_it_does():
    close = SETTINGS[SETTINGS.index("function closeSettingsModal(") :]
    close = close[: close.index("\n}\n")]
    assert "window.uiSettlingUntil = performance.now() + 400;" in close
    # Before the dialog is hidden, so every read after the hide is inside the window.
    assert close.index("uiSettlingUntil") < close.index('classList.add("hidden")')


def test_the_morph_step_and_its_wake_wait_out_an_arriving_page_before_they_sync_the_rest():
    step = MORPH[MORPH.index("const step = () => {") :]
    step = step[: step.index("rest.sync(box, low.state)")]
    assert "uiSettlingUntil" in step and "setTimeout(step, arriving + 16)" in step
    wake = MORPH[MORPH.index("m.wake = () => {") :]
    wake = wake[: wake.index("rest.sync(rig.box, low.state)")]
    assert "uiSettlingUntil" in wake and "setTimeout(m.wake, arriving + 16)" in wake
