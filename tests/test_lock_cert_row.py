"""Source text: the alignment shows only in a drawn browser on a LAN page. The certificate link and its '?' on the lock card share one centre line.

The link is the card's only `<a>` among `.lock-forgot` buttons: a button
centres its words in a tall box by itself, a block link draws them at the top,
so "Install the certificate" sat 7px above its '?' (measured in WebKitGTK as a
second device).
"""

import re
from pathlib import Path

CSS = Path(__file__).resolve().parents[1] / "frontend" / "css" / "01-forms-settings.css"


def test_the_certificate_link_centres_its_words() -> None:
    rule = re.search(r"\n\.lock-lan-cert \.lock-forgot \{([^}]*)\}", CSS.read_text(encoding="utf-8"))
    assert rule
    assert "display: inline-flex" in rule.group(1)
    assert "align-items: center" in rule.group(1)
