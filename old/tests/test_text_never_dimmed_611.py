"""Source text: frontend/css/04-chat-dock-appearance.css, frontend/css/09-editor.css.

L-ui-modernisation-611: a row held back by an off parent dims its controls, never
its words (opacity on the glass helper text measured 2.47:1 light, 3.52:1 dark),
and the Packages "Details" fold label is full-strength text, not muted on a
translucent card (4.25:1 dark)."""
import re
from pathlib import Path

CSS = Path(__file__).resolve().parent.parent / "frontend" / "css"


def _rule(css: str, selector: str) -> str:
    start = css.index(selector + " {")
    return css[start : css.index("}", start)]


def test_a_dependent_row_dims_only_its_controls():
    css = (CSS / "04-chat-dock-appearance.css").read_text(encoding="utf-8")
    assert not re.search(r"\.dependent-off\s*\{[^}]*opacity", css)
    dim = css[css.index(".dependent-off:not(:hover,:focus-within) :is(input,select,button)") :]
    assert "opacity: 0.6" in dim[: dim.index("}")]


def test_the_packages_details_label_is_not_muted():
    css = (CSS / "09-editor.css").read_text(encoding="utf-8")
    assert "color: var(--text)" in _rule(css, ".extras-more > summary")
