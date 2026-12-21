"""Owner, 2026-12-21: "what i,mages do I have?" got "I couldn't find anything
on "mages"". A comma typed inside a word, with no space either side, is a slip
when the letters joined make a word; a list typed without spaces
("apples,pears") and a number ("1,000") keep theirs."""

from tessellate.ai import question_noise


def test_a_comma_wedged_in_a_word_is_dropped():
    assert question_noise.tidy("what i,mages do I have?") == "what images do I have?"
    assert question_noise.tidy("show my not,es") == "show my notes"


def test_a_list_and_a_number_keep_their_commas():
    assert question_noise.tidy("apples,pears") == "apples,pears"
    assert question_noise.tidy("I spent 1,000 dollars") == "I spent 1,000 dollars"
    assert question_noise.tidy("hi, how are you") == "hi, how are you"


import pytest


@pytest.mark.parametrize("QUESTION", ["what images do I have?", "what i,mages do I have?"])
def test_the_owners_question_lists_the_picture(client, session, QUESTION):
    """The whole turn, no model: the stream answers with the image, not "mages"."""
    import json
    from datetime import datetime

    from tessellate.core.database import MediaUpload

    session.add(MediaUpload(filename="a1.png", original_name="garden.png", created_at=datetime(2026, 12, 1, 9)))
    session.commit()
    client.post("/entries", json={"content": "Golf on Saturday with Sam"})
    text = ""
    with client.stream("POST", "/chat/stream", json={"question": QUESTION}) as response:
        for line in response.iter_lines():
            if line.strip():
                ev = json.loads(line)
                text += ev.get("delta", "") if ev.get("type") == "answer" else ""
    assert "garden.png" in text and "mages" not in text.replace("images", ""), text
