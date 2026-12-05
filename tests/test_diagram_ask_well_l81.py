"""Source text: a CSS rule's min-height and padding are the contract here, and no browser runs in the unit suite (L-general-81: the Ask form's well is a minimum, so a 44 px send never stands out of it)."""
import re
from pathlib import Path

CSS = (Path(__file__).resolve().parent.parent / "frontend" / "css" / "diagram-lazy.css").read_text()


def _rule(selector: str) -> str:
    m = re.search(r"^" + re.escape(selector) + r" \{([^}]*)\}", CSS, re.M)
    assert m, selector
    return m.group(1)


def test_the_ask_well_grows_to_hold_its_send_button():
    body = _rule(".search-field.dgm-ai-form")
    assert "height: auto;" in body
    assert "min-height: var(--control-h);" in body
