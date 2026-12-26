"""L-chat-729: renaming a title-less note must not replace its body with `# title`.

`retitled` replaced the first non-blank line "heading or not". For a note that
starts with a sentence, that sentence is the body, not a title.
"""

from __future__ import annotations

import pytest

from tessellate.ai import act_steps


@pytest.mark.parametrize(
    ("content", "want"),
    [
        # heading note: the heading line is the title
        ("# Atlas ideas\n\nwhat if the graph clustered?", "# Bus day\n\nwhat if the graph clustered?"),
        # title-only note: nothing else to lose
        ("Atlas ideas", "# Bus day"),
        # title-less notes: the body survives, the title goes above it
        (
            "I missed the bus to uni, but I ran into a uni friend. We talked for an hour.",
            "# Bus day\n\nI missed the bus to uni, but I ran into a uni friend. We talked for an hour.",
        ),
        (
            "Putter grip feels too thin, try a bigger one.\nAlso check the loft.",
            "# Bus day\n\nPutter grip feels too thin, try a bigger one.\nAlso check the loft.",
        ),
        # a short plain first line over a body is a title written without `#`
        ("Atlas ideas\nwhat if", "# Bus day\nwhat if"),
    ],
)
def test_a_rename_keeps_the_body(content, want):
    got = act_steps.retitled(content, "Bus day")
    assert got == want
    body_words = set(content.replace("#", " ").split()) - {"Atlas", "ideas"}
    assert body_words <= set(got.split()), "a word of the body went"
