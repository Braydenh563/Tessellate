"""L-chat-733: the reply to "What should the note say?" is the note's text."""

from datetime import datetime

from tessellate.ai import reading

NOW = datetime(2026, 11, 10, 9, 0)


def test_the_reply_to_a_bare_new_note_is_its_text():
    turn = {"text": "new note"}
    assert reading._follow_slot("Bought new golf shoes for 120 dollars", turn, NOW) == "note: Bought new golf shoes for 120 dollars"


def test_a_question_after_new_note_is_not_a_slot_answer():
    turn = {"text": "new note"}
    assert reading._follow_slot("what is on my list?", turn, NOW) is None
    assert reading._follow_slot("show my newest notes", turn, NOW) is None


def test_the_chat_makes_the_note_instead_of_searching(client, session, monkeypatch):
    import tests._seed_1031c as seed_c

    go = seed_c.asker(client, monkeypatch)
    history = [{"question": "new note", "answer": "What should the note say?"}]
    text, _ = go("Bought new golf shoes for 120 dollars", history=history)
    assert "I will make a new note" in text and "golf shoes" in text
