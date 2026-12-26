"""L-chat-733: the answer to "What should the note say?" is the note, not a search."""
import pytest

from tessellate.ai import composer_suggest as cs


def _hist(question: str, kind: str) -> list[dict]:
    return [{"question": question, "answer": cs._DETAIL[kind]}]


@pytest.mark.parametrize(("reply", "said"), [
    ("Bought new golf shoes for 120 dollars", "note: Bought new golf shoes for 120 dollars"),
    ("buy milk", "note: buy milk"),
])
def test_new_note_slot_is_filled(reply, said):
    assert cs.pending_kind(_hist("new note", "new")) == "new"
    assert cs.fill_slot(reply, _hist("new note", "new"), []) == said


def test_reminder_slot_is_filled():
    assert cs.fill_slot("call mum on Friday at 9", _hist("make me a reminder", "reminder"), []) == "remind me to call mum on Friday at 9"
    assert cs.fill_slot("to call mum", _hist("make me a reminder", "reminder"), []) == "remind me to call mum"


@pytest.mark.parametrize("reply", ["what is on today", "delete the gym note", "show my reminders", "new note?"])
def test_a_new_ask_is_not_the_slot(reply):
    assert cs.fill_slot(reply, _hist("new note", "new"), []) is None


def test_no_slot_without_the_ask():
    assert cs.fill_slot("buy milk", [{"question": "hello", "answer": "Hi."}], []) is None
