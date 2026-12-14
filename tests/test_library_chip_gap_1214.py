"""Source text: the gap is a CSS rule, and the check that it renders is a sweep, so this reads the sheet.

The owner, 2026-12-14: "no vertical gap" between the Library's kind chips and the first row of cards.
Measured at 1854 wide: the chips' bottom and the grid's top were both 220px; with the rule, 220 and 232.
The ring-room rule takes the chips' 4px back as a negative margin with an id's specificity, so the gap
has to come from a rule scoped by the tab's id and use a spacing token.
"""

from __future__ import annotations

import re
from pathlib import Path

CSS = (Path(__file__).resolve().parent.parent / "frontend" / "css" / "library-lazy.css").read_bytes().decode("utf-8")


def test_the_kind_chips_keep_a_token_gap_above_the_cards():
    rule = re.search(r"\n#tab-library \.library-filters \{([^}]*)\}", CSS)
    assert rule, "the #tab-library .library-filters rule is gone"
    assert re.search(r"margin-bottom:\s*var\(--space-\d\)", rule.group(1)), rule.group(1)
