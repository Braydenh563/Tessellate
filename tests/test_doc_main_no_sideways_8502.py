"""Source text: the bar needs a real window at 150% scaling, measured by hand.

The document card scrolls down only: a head rounded one pixel wide at 150% drew a sideways bar (L-documents-8502)."""

import re
from pathlib import Path

CSS = Path(__file__).resolve().parents[1] / "frontend" / "css" / "04-chat-dock-appearance.css"


def test_the_document_card_never_scrolls_sideways():
    text = re.sub(r"/\*.*?\*/", "", CSS.read_text(encoding="utf-8"), flags=re.S)
    rule = re.search(r"\n\.doc-main \{(.*?)\n\}", text, re.S)
    assert rule
    assert re.search(r"overflow:\s*hidden auto;", rule[1])
    assert "overflow-x" not in rule[1]
