"""A Markdown file whose structure is headings makes a map with them in it (found 2026-12-23: it made an empty map)."""
import pytest

from tessellate.api.wb_import import _parse_markdown_outline


def _words(nodes):
    return [(node["text"], _words(node["children"])) for node in nodes]


@pytest.mark.parametrize(
    ("content", "title", "topics"),
    [
        ("## One\n\n## Two\n\n### Three\n", "", [("One", []), ("Two", [("Three", [])])]),
        ("# Plan\n\n## One\n- a\n  - b\n\n## Two\n- c\n", "Plan", [("One", [("a", [("b", [])])]), ("Two", [("c", [])])]),
        ("# Plan\n\n- a\n  - b\n", "Plan", [("a", [("b", [])])]),
        ("- a\n#tag is not a heading\n- b\n", "", [("a", []), ("b", [])]),
        ("# Only a name\n", "Only a name", []),
    ],
)
def test_headings_are_topics(content, title, topics):
    parsed_title, nodes = _parse_markdown_outline(content)
    assert (parsed_title, _words(nodes)) == (title, topics)


def test_words_under_a_heading_are_its_note():
    _, nodes = _parse_markdown_outline("# Plan\n\n## One\nWhy it matters.\n\nAnd more.\n")
    assert nodes[0]["style"]["note"] == "Why it matters.\n\nAnd more."
