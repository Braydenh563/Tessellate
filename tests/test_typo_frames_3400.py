"""L-chat-3400: real words typed for others, read by the words around them."""

import pytest

from tessellate.ai import question_noise


def _read(line: str) -> str:
    said = question_noise.repair(line)
    return said if isinstance(said, str) else said[0]


@pytest.mark.parametrize(
    ("typed", "meant"),
    [
        ("whe id I plant the tomatoes", "when did I plant the tomatoes"),
        ("whatt dis I write last week", "what did I write last week"),
        ("then is my passport remnider", "when is my passport reminder"),
        ("whta aout pricing", "what about pricing"),
        ("what shpuld I brig", "what should I bring"),
        ("how maby remindes do I have", "how many reminders do I have"),
        ("how many boards did I male this motnh", "how many boards did I make this month"),
        ("wh is it wirh", "who is it with"),
        ("what dose mum lik", "what does mum like"),
        ("what's a 20% tio on 84.50", "what's a 20% tip on 84.50"),
        ("what is 84 divide by 7", "what is 84 divided by 7"),
        ("ohw do I make a mind nap", "how do I make a mind map"),
        ("how do I attach a fill to a nore", "how do I attach a file to a note"),
        ("delete the Garden nite", "delete the Garden note"),
        ("what's dye next werk", "what's due next week"),
        ("what do my notes aay about slee", "what do my notes say about sleep"),
        ("summaries my notes from last wee", "summarise my notes from last week"),
    ],
)
def test_a_frame_reads_the_word_meant(typed, meant):
    assert _read(typed) == meant


@pytest.mark.parametrize(
    "line",
    ["then is it on Friday", "who is the male nurse", "did I dye the shirt", "what id number is on my passport", "the brig sailed at night"],
)
def test_a_line_with_no_slip_is_left(line):
    assert _read(line) == line


def test_what_is_dictated_after_note_colon_is_kept_as_typed():
    assert _read("male a note: the floa valce is stuck") == "make a note: the floa valce is stuck"
    assert _read("remind me to call um tomorrowat 9am") == "remind me to call mum tomorrow at 9am"
