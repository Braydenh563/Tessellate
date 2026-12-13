"""Source text: the credits links' size floor is a CSS rule, and no layout engine runs in pytest.

Devibecode programme, Help pass (L-world-class-106 and 396, 22.4): the credits links are targets.

Settings > Help > Credits lists each library as a block link. Measured at
1366x768 (dv/B audit.js, 19 of 20 runs): 13 links, each 22px tall, under the
24px floor WCAG 2.2 sets (`--target-min`, 28px). The rule gives the link the
floor as a `min-height`, centred, so the row grows and the text stays put.
"""
import re
from pathlib import Path

CSS = (Path(__file__).resolve().parent.parent / "frontend/css/01-forms-settings.css").read_text()


def test_credits_links_meet_the_target_floor():
    m = re.search(r"\.credits-rows\s*>\s*li\s*>\s*a\s*\{([^}]*)\}", CSS)
    assert m, "a rule for the credits links"
    body = m.group(1)
    assert re.search(r"min-height:\s*var\(--target-min\)", body)
    assert re.search(r"min-width:\s*var\(--target-min\)", body)  # "D3" is 20px wide
    assert "align-items: center" in body
