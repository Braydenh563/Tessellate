"""L-chat-766: no greeting carries two commas, with the name taken or not.

"Interesting, lazy afternoon, Brayden." came from a line with a comma of its own and the name after it; the name now
goes on only where the line has no other comma, and no line has two of its own. Every producible line is checked.
"""

from __future__ import annotations

import pytest

from tests._greeting_lines import all_lines, shown


@pytest.mark.parametrize("names_you", [False, True])
def test_no_line_has_two_commas(names_you: bool) -> None:
    lines = all_lines()
    # A guard that the enumeration reaches the corpus, not a count of it: chatD's whole-sentence rewrite
    # (L-chat-930, e3e35aef) took the producible lines from over 3,000 to 879 (measured 2026-12-20).
    assert len(lines) > 800
    bad = [(v, s, shown(v, line, names_you=names_you)) for v, s, line in lines if shown(v, line, names_you=names_you).count(",") >= 2]
    assert bad == []
