"""L-chat-1103 part 4: the audit of the no-model writers (INBOX 1618: summaries, titles, tidy).

Each case is one input put through the writer by rule, with what must hold. Findings that are not fixed
here are LEDGER rows, named in the docstrings."""

from __future__ import annotations

import pytest

from tessellate.ai import composer_gist, composer_tidy, no_model_text


@pytest.mark.parametrize("text", ["I am in the 3rd year, you know.", "It was fine, honestly.", "We met on Monday, you know", "It was good, basically. Then we left, really."])
def test_formal_never_leaves_a_comma_before_the_stop(text):
    """A filler that ended a clause used to leave "year,." behind."""
    said = composer_tidy.formally(text)
    assert ",." not in said and not said.rstrip(".").endswith(","), said


@pytest.mark.parametrize("text", ["i dont know wich way. teh dog barked", "I am japanese", "- item one\n- item two", "# Heading\n\nsome  text   here and  and again", "it's fine"])
def test_tidy_and_formal_are_settled_after_one_pass(text):
    for write in (composer_tidy.tidy, composer_tidy.formally):
        once = write(text)
        twice = write(once)
        assert twice == once, (write.__name__, text, once)


@pytest.mark.parametrize("draft", ["Dinner with Sam on friday at 7. Bring wine.", "## Plan\n- a\n- b", "# \n\nbody text here", "   ", "a"])
def test_a_title_is_the_drafts_own_words_and_never_longer_than_the_cap(draft):
    title = no_model_text.draft_title(draft)
    assert len(title.split()) <= no_model_text.TITLE_WORDS + 1 and title == title.strip()
    assert all(word.strip(".,:;") in draft or word.lower() in draft.lower() for word in title.split()), (draft, title)


def test_a_split_never_keeps_the_title_line_as_the_first_line_of_the_content():
    """INBOX 1618's own case: "# Uni is done!! :D" was both the title and the body's first line."""
    parts = no_model_text.split_notes("# Uni is done!! :D\n\nI handed in the assignment. Went to the gym. Golf at Windaroo was good.", 5)
    assert parts
    for part in parts:
        assert not part.content.lstrip().lower().startswith(part.title.lower()), (part.title, part.content)


def test_a_gist_is_a_whole_sentence_of_the_note():
    note = "# Boiler\n\n" + "The boiler was serviced on Monday. " * 30
    gist = composer_gist.gist(note)
    assert gist.endswith(".") and gist in note
