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


# --- count, total, filter and sort over the last answer's items (L-chat-738) ------------------------

_SUBS = [{"question": "what are my subscriptions", "answer": (
    "Netflix is 17 a month, from your Subscriptions note.\n**Also:** Spotify is 12 a month. iCloud is 4.50 a month."
)}]


def test_total_them_sums_the_listed_amounts(monkeypatch):
    _pin(monkeypatch)
    assert composer_chat.reply("total them", _SUBS) == "33.50 a month in all: 17 + 12 + 4.50."


def test_how_many_over_a_bound_and_about_a_word(monkeypatch):
    _pin(monkeypatch)
    assert composer_chat.reply("how many of them are over 10", _SUBS) == "Two of the three I listed: Netflix is 17 a month and Spotify is 12 a month."
    assert composer_chat.reply("how many are about netflix", _SUBS) == "One of the three I listed: Netflix is 17 a month."
    assert composer_chat.reply("how many are there", _LISTED[:1]) == "Three, in what I listed."


def test_sort_them_by_date_lists_oldest_first(monkeypatch):
    _pin(monkeypatch)
    said = composer_chat.reply("sort them by date", _LISTED)
    assert said.splitlines() == ["By date, oldest first:", "- You applied to PwC on 3 December", "- You applied to Deloitte on 5 December", "- KPMG applications close on 15 January"]


def test_no_list_leaves_the_turn_to_search(monkeypatch):
    _pin(monkeypatch)
    assert composer_chat.reply("how many are there", [{"answer": "None of your notes give a passport number."}]) is None
    assert composer_chat.reply("total them", [{"answer": "Netflix is 17 a month, from your Subscriptions note."}]) is None
