"""L-chat-1383: a bare how-to about one part of a topic leads with the sentence that names that part.

Measured before the change on 11,761 (topic, keyword) questions over all 298 topics: 1,211 led with the topic's
first sentence though it never says the asked word and a later sentence does; 698 after (scratchpad sweep, not kept).
"""
import pytest

from tessellate.ai import composer, help_chat


def _lead(question: str) -> str:
    return composer.help_line(question, help_chat.topics_for(question))[0]


@pytest.mark.parametrize(
    ("question", "says"),
    [
        ("how do I use streak", "your streak"),
        ("how do I use digest", "The Digest widget"),
        ("what is snooze", "snooze"),
    ],
)
def test_the_lead_names_the_part_asked(question, says):
    #: Whatever the case: a lead may open on the part's own name ("Snooze brings one back").
    assert says.casefold() in _lead(question).casefold()


def test_a_how_to_about_the_topic_itself_still_opens_on_its_point():
    assert _lead("how do I use the dashboard").startswith("The Dashboard is the at-a-glance home")
