"""Source text: two layout facts only a browser computes, held as the two declarations that make them.

Measured on a 390px phone (roam 1226): a favourite's title sat over its preview, because the filled star
was a block inside the title's line; and a reminder's linked note ran 24px past its card."""

from __future__ import annotations

import re
from pathlib import Path

CSS = Path(__file__).resolve().parents[1] / "frontend" / "css"


def _rule(file: str, selector: str) -> str:
    text = (CSS / file).read_text(encoding="utf-8")
    found = re.search(r"(?m)^" + re.escape(selector) + r" \{([^}]*)\}", text)
    assert found, selector
    return found.group(1)


def test_the_filled_star_does_not_break_its_line():
    assert "display: inline-block;" in _rule("07-whiteboard-misc.css", ".ph-star.star-fill::before")


def test_a_reminders_column_is_no_wider_than_its_row():
    assert "grid-template-columns: minmax(0, 1fr);" in _rule("reminders-lazy.css", ".reminder-main")
