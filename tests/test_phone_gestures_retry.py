"""Source text: a script that fails to load needs a browser to show (run by hand, L-ui-modernisation-6604).

`ensureModule` forgets a failed load, so asking again is all a retry takes: the phone's
row gestures are asked for on every press in the phone band, not only when the band changes.
"""

from pathlib import Path

SHELL = (Path(__file__).resolve().parent.parent / "frontend" / "js" / "phone-shell.js").read_text(encoding="utf-8")


def test_a_press_asks_again_for_the_phone_gestures():
    assert 'addEventListener("pointerdown", () => matchMedia(PHONE_TABS).matches && ensureModule("phoneGestures")' in SHELL
