"""'Which is newest?' over the last answer's dated items (L-chat-738, L-chat-1894), and the F-14 turns."""

from datetime import date

from tessellate.ai import composer_chat, composer_long, composer_newest, intent
from tessellate.core import clock

_LISTED = [{"question": "what are my job applications", "answer": (
    "You applied to PwC on 3 December, from your Job applications note.\n"
    "**Also:** You applied to Deloitte on 5 December. KPMG applications close on 15 January."
)}, {"question": "and the second one?", "answer": "I count two notes about Deloitte."}]


def _pin(monkeypatch):
    monkeypatch.setattr(clock, "today", lambda: date(2026, 12, 20))


def test_newest_is_the_latest_past_date_of_the_listed_answer(monkeypatch):
    _pin(monkeypatch)
    said = composer_chat.reply("which is newest?", _LISTED)
    assert said == "The newest is this one: you applied to Deloitte on 5 December."


def test_oldest_and_a_closing_date_ahead_is_not_newest(monkeypatch):
    _pin(monkeypatch)
    assert "PwC" in composer_newest.reply("which one is the oldest?", _LISTED)
    assert "KPMG" not in composer_newest.reply("what's the latest", _LISTED)


def test_no_list_no_answer(monkeypatch):
    _pin(monkeypatch)
    assert composer_newest.reply("which is newest?", [{"answer": "Your dentist is on 3 December."}]) is None
    assert composer_newest.reply("which is newest?", []) is None
    assert composer_newest.reply("which phone is newest on the market", _LISTED) is None


def test_a_lead_in_then_a_question_after_a_comma_is_asked_on_the_question():
    reading = composer_long.read("i need to figure out what to study this week, what exams are coming up?")
    assert reading.question == "what exams are coming up?"
    assert not reading.statement


def test_actually_never_mind_is_a_closer_and_a_reset():
    assert composer_chat.reply("actually never mind", [{"question": "x", "answer": "An answer."}])
    assert intent.classify("actually never mind") == "smalltalk"
