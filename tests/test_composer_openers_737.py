"""L-chat-737: openers, corrections and "never mind" are read as what they are."""

from tests._clock import pin_clock
from tests._seed_acts_735 import NOW, seed, turns


def _seeded(client, session, monkeypatch, *said):
    pin_clock(monkeypatch, NOW)
    seed(session)
    return turns(client, *said)[-1]


def test_an_opener_is_not_searched(client, session, monkeypatch):
    last = _seeded(client, session, monkeypatch, "by the way when is the accounting exam")
    assert "12 January" in last["text"]
    assert "written" not in last["text"]


def test_back_to_keeps_the_subject_and_searches_no_filler(client, session, monkeypatch):
    last = _seeded(client, session, monkeypatch, "tell me about the trip to lisbon", "ok back to the trip, who's going?")
    assert "Sam and Tom" in last["text"]
    assert "“back”" not in last["text"]


def test_no_i_meant_asks_the_turn_before_again(client, session, monkeypatch):
    last = _seeded(client, session, monkeypatch, "show me the gym routine note", "no, I meant the chess club")
    assert "Chess club" in last["text"] and "Gym routine" not in last["text"]


def test_actually_never_mind_drops(client, session, monkeypatch):
    last = _seeded(client, session, monkeypatch, "show me the gym routine note", "actually never mind")
    assert "did not catch" not in last["text"]


def test_words_of_a_note_title_are_not_openers():
    from tessellate.ai import composer_openers

    assert composer_openers.reword("well being notes", []) == "well being notes"
    assert composer_openers.reword("right of way", []) == "right of way"
    assert composer_openers.reword("ok so what is my handicap", []) == "what is my handicap"
