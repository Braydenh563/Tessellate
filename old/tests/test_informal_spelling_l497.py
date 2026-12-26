"""L-chat-497 (composer audit 28): informal spelling was repaired to the wrong word or not at
all. "wat do i no about clowd computing" read "close computing" in a notebook tagged cloud;
"wot did i rite yesterday" said none of the notes mention "rite". Repair now prefers the
notebook's own word when the speller has two, and reads chat spellings of a verb after its subject."""

from __future__ import annotations

from datetime import date

from tessellate.ai import composer, question_noise

NOTES = [
    {"id": 1, "title": "Cloud computing lecture", "content": "AWS and Azure cloud services compared.", "created_at": "2026-12-01T10:00:00", "tags": ["cloud"]},
    {"id": 3, "title": "Journal", "content": "Wrote about the hike and the rain.", "created_at": "2026-12-11T10:00:00", "tags": []},
    {"id": 4, "title": "Monthly budget", "content": "Rent $1,520\nGroceries: 400", "created_at": "2026-11-01T10:00:00", "tags": ["money"]},
]


def _text(question: str) -> str:
    return composer.compose(question, NOTES, today=date(2026, 12, 12))["text"]


def test_the_notebooks_own_word_wins_over_the_dictionarys():
    assert question_noise.repair("what about clowd computing", known=frozenset({"cloud"})) == "what about cloud computing"
    text = _text("wat do i no about clowd computing")
    assert "close" not in text and "cloud computing" in text, text


def test_chat_spellings_of_a_verb_are_read_after_their_subject():
    assert question_noise.repair("wot did i rite yesterday") == "what did i write yesterday"
    text = _text("wot did i rite yesterday")
    assert "Journal" in text and "rite”" not in text, text
    #: A real word elsewhere stays itself.
    assert question_noise.repair("the rite of spring") == "the rite of spring"


def test_short_forms_and_symbols_still_find_their_notes():
    assert "Monthly budget" in _text("notes abt money")
