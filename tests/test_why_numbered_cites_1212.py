"""Source text: deep audit 1212 AI row 16 (L-chat-538). The Why trail said
"Cited none of them by line" under a model answer holding [1]."""

from tessellate.ai import why


def test_a_numbered_mark_names_its_note():
    notes = [{"id": 7, "content": "a"}, {"id": 9, "content": "b"}]
    assert why.numbered_cites("The pressure is 1.5 bar [2].", notes) == {"9"}


def test_a_mark_past_the_notes_names_nothing():
    assert why.numbered_cites("See [3] and [0].", [{"id": 7}]) == set()
