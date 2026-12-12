"""The Writing room's diagram check knows kanban, xychart, quadrant and sequence (L-chat-425)."""

import pytest

from tessellate.ai import composer_mermaid as cm
from tessellate.ai import composer_mermaid_more as more

NOTES = [{"id": 1, "title": "Chores", "content": "- [ ] pay rent\n- [x] buy milk\n- [ ] doing: fix bike in progress"}]


@pytest.mark.parametrize(
    ("phrase", "kind"),
    [
        ("make a kanban of my tasks", "kanban"),
        ("an xy chart of my runs", "xychart"),
        ("a quadrant of my projects by effort and value", "quadrant"),
        ("a sequence diagram of the login steps", "sequence"),
        ("make a flowchart of this", "flowchart"),
        ("make a diagram", ""),
    ],
)
def test_wanted_reads_the_new_kinds(phrase, kind):
    assert cm.wanted(phrase) == kind


def test_drafted_draws_a_kanban_fence():
    text, said = more.drafted("make a kanban of my tasks", NOTES)
    assert text.startswith("```mermaid\nkanban") and text.rstrip().endswith("```")
    assert "kanban" in said


def test_drafted_says_why_when_nothing_to_draw():
    text, said = more.drafted("make a kanban of my tasks", [{"id": 2, "title": "x", "content": "no boxes here"}])
    assert text == "" and "kanban" in said


def test_a_plain_diagram_ask_is_not_taken_by_the_new_kinds():
    assert more.drafted("make a flowchart of this", NOTES) is None
    assert cm.drafted("1. a\n2. b\n3. c", "make a kanban of this", None)[0].startswith("```mermaid")
