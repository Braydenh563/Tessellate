"""Source text: the behaviour is in the browser and was measured there; this pins the wiring. L-documents-1548: a fold made with the pointer does not peek open again under the pointer that made it."""

from pathlib import Path

from tests._app_js import app_js_text

CSS = Path("frontend/css/07-whiteboard-misc.css").read_text()


def test_a_pointer_fold_holds_the_peek_off_until_the_pointer_moves_on() -> None:
    js = app_js_text()
    assert "if (folded && event.detail > 0) holdPeekOff(aside, event);" in js
    body = js[js.index("function holdPeekOff") :][:700]
    assert 'classList.add("sidebar-peek-held")' in body and "Math.hypot" in body and "< 8" in body


def test_the_held_aside_takes_no_pointer() -> None:
    rule = CSS[CSS.index(".layout-sidebar-collapsed > .sidebar-collapsed.sidebar-peek-held {") :].split("}")[0]
    assert "pointer-events: none;" in rule and "--sb-peek-events: none;" in rule and "!important" not in rule
