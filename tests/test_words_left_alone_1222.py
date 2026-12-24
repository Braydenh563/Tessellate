"""What the reading of a typed line leaves alone: the notebook's own short words, a temperature, and the second side of
a comparison (the reds of 2026-12-22: "jr pass" read as "jar pass", "iaas" as "is", "ran" as "rain")."""

import pytest

from tessellate.api import typed_line
from tessellate.ai import composer, question_noise, typo_context
from tessellate.search import own_vocabulary

NOTES = [{"id": 1, "title": "", "content": "jr pass is not worth it under 7 days", "tags": []}]


@pytest.mark.parametrize("said", ["convert 100 f to c", "what is 20 c in f", "walked compared to ran", "walked vs ran"])
def test_a_line_that_is_right_is_not_changed(said):
    assert question_noise.repair(said) == said


def test_a_two_letter_word_of_the_notes_stands():
    token = typo_context.CTX.set(typo_context.of_notes(NOTES))
    try:
        assert question_noise.repair("what is the jr pass advice") == "what is the jr pass advice"
    finally:
        typo_context.CTX.reset(token)


def test_a_small_word_struck_backwards_in_a_note_is_not_one_of_its_words():
    assert "ot" not in typo_context.note_words([{"content": "went ot the shop"}])


def test_a_word_anything_holds_is_the_notebooks(client, session):
    client.post("/entries", json={"content": "Renewed the iaas contract."})
    assert own_vocabulary.spelt_so(session, ["iaas", "paas"]) == {"iaas"}


def test_what_about_a_name_keeps_the_question_about_it():
    follow = composer.follow_on("what about Lisbon?", [{"question": "What do my notes say about running?", "answer": "x"}])
    assert follow.question == "What do my notes say about Lisbon?"


def test_a_typed_line_is_read_against_the_notebook(client, session):
    """The front door every chat, search and reminder goes through (2026-12-22: it raised, and nothing here took it)."""
    client.post("/entries", json={"content": "Renewed the iaas contract."})
    with typed_line.minding(session, "u know wat the iaas contract is"):
        assert "iaas" in question_noise.repair("wat is the iaas contract")
