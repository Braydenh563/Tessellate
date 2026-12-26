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


def test_rendered_words_run_the_way_their_first_letter_does():
    """An answer in Arabic from a model was laid out left to right with its bullets on the left (2026-12-26): it is drawn by
    `renderMarkdown`, not in a `.msg-body`. Measured after: its lines end at the right edge, 1181 of 1181."""
    js = (CSS.parent / "js" / "navigation.js").read_text(encoding="utf-8")
    body = js[js.index("function renderMarkdown(container") :][:4000]
    assert re.search(r"const stamp = .*?el\.dir = \"auto\"", body, re.S) and "stamp(list, listLine)" in body


def test_the_pencil_after_a_chat_name_does_not_split_it():
    css = (CSS / "02-chat-graph.css").read_text(encoding="utf-8")
    rule = css[css.index(".chat-title::after {") :]
    assert "unicode-bidi: isolate" in rule[: rule.index("}")]
