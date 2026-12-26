"""Source text: what renders needs a browser (measured in the running app).

L-chat-883: an Arabic question, chat answer or title was laid out left to
right, so its full stop and question mark sat at the wrong end. The places
that hold the person's words take each paragraph's own direction (notes' cards
already did, L-general-479)."""

from __future__ import annotations

import re
from pathlib import Path

CSS = Path(__file__).resolve().parents[1] / "frontend" / "css"


def test_boxes_and_chat_words_take_their_own_direction():
    text = "".join(p.read_text(encoding="utf-8") for p in sorted(CSS.glob("0*.css")))
    rules = [m.group(1) for m in re.finditer(r"(?:(?<=[{}])|\A)([^{}]+)\{\s*unicode-bidi: plaintext;\s*\}", re.sub(r"/\*.*?\*/", "", text, flags=re.S))]
    held = " ".join(rules)
    for selector in ("textarea", 'input[type="text"]', ".msg-body", ".conv-name", ".chat-title", ".notes-rail-subject"):
        assert selector in held, selector
