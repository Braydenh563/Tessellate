"""The Guide answers the three concepts it lacked (L-chat-2223)."""

import pytest

from tessellate.ai import help_chat


@pytest.mark.parametrize(
    ("question", "topic"),
    [
        ("what is a board", "what-is-board"),
        ("what is a note", "what-is-note"),
        ("how do I make a note private", "private-note"),
    ],
)
def test_a_concept_question_opens_on_its_own_topic(question, topic):
    assert help_chat.topics_for(question)[0]["id"] == topic
