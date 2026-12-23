"""Every tool in Settings says what it does in words for a person.

The owner, 2026-12-23, over Settings, Tools: the rows read "Your turn ENDS; their
reply..." and "Finds where the user's notes disagree", the model's own instructions.
"""

from __future__ import annotations

import re

import tessellate.ai.composer  # noqa: F401  (import order: tools reads it)
from tessellate.ai.tools import TOOLS, tool_catalog
from tessellate.ai.tools.plain_words import PLAIN_WORDS
from tests._css_paths import css_text


def test_every_tool_has_a_line_and_no_line_is_left_over():
    assert set(PLAIN_WORDS) == set(TOOLS)


def test_the_catalogue_speaks_to_the_person():
    said = {row["name"]: row["description"] for row in tool_catalog()}
    assert said == {name: PLAIN_WORDS[name] for name in TOOLS}
    for name, words in said.items():
        assert len(words) <= 95, (name, len(words))
        assert words.endswith("."), name
        assert not re.search(r"\bthe user\b|_|\bids?\b|\b[A-Z]{3,}\b|returns\b", words), (name, words)


def test_the_model_keeps_its_own_words():
    assert "turn ENDS" in TOOLS["ask_user"].description


def test_one_line_between_two_tool_rows():
    """The list item drew a line under itself and the row inside drew one on top: two lines, 24px apart."""
    css = re.sub(r"/\*.*?\*/", "", css_text(), flags=re.S)
    rule = re.search(r"#tool-list > li\[data-tool\]\s*\{([^}]*)\}", css)
    assert rule and "border-bottom: 0" in rule.group(1)
