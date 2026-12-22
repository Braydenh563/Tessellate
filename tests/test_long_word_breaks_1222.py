"""Source text: a pasted link or any long unbroken word wraps inside a chat bubble and an Ask answer.

At 390 px a long link in your own message ran out of its bubble and was cut at the pane's edge, and one in an Ask
answer ran out of the answer card (chat hunt, 2026-12-22; measured in the browser: 251 px of bubble, 1333 px of text).
"""

from __future__ import annotations

import re

import pytest

from tests._css_paths import CSS_DIR


@pytest.mark.parametrize(("name", "rule"), [("02-chat-graph.css", ".msg"), ("01-forms-settings.css", ".answer")])
def test_a_long_word_breaks(name: str, rule: str):
    """Read from the stylesheet: nothing in this suite lays a page out."""
    css = re.sub(r"/\*.*?\*/", "", (CSS_DIR / name).read_text(encoding="utf-8"), flags=re.S)
    body = re.search(rf"^{re.escape(rule)} \{{(.*?)\}}", css, re.S | re.M).group(1)
    assert "white-space: pre-wrap" in body
    assert "overflow-wrap: break-word" in body  # not `anywhere`: that shrinks a table's columns to one letter
