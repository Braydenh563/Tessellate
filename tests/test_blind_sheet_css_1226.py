"""Source text: only a browser lays the sheet out (measured at 1366 and 390), so the rules are all there is here."""

import re
from pathlib import Path

CSS = Path(__file__).resolve().parents[1] / "frontend" / "css" / "bench-lazy.css"


def test_a_long_model_name_stays_inside_the_sheet():
    css = CSS.read_text(encoding="utf-8")
    column = re.search(r"\.blind-columns > \.field \{([^}]*)\}", css).group(1)
    assert "min-width: 0" in column
    assert re.search(r"\.blind-columns select,\s*\.blind-columns input \{[^}]*width: 100%", css)
    #: What follows the columns (status, answers, scores), by tag: `*` sits in the bucket every element is matched against.
    after = r"\.blind-columns ~ div,\s*\.blind-columns ~ ul,\s*\.blind-columns ~ p \{[^}]*overflow-wrap: anywhere"
    assert re.search(after, css)
