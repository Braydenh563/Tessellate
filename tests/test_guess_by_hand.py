"""A guess the reader missed is marked by hand, and one it read wrongly is said to be none (`POST /promises/guesses`).

Both are the person's word on a sentence, kept in `promise_marks` as an answer is: the note and a hash, never the words."""

from __future__ import annotations

from datetime import timedelta

import pytest

from tessellate.ai import promises, promises_guess
from tessellate.core.database import Entry
from tessellate.repo import promises as promise_rows
from tests._clock import SUITE_NOW, pin_clock

#: Missed by the reader in a blind trial: what this is for. If one is read one day, take another it misses.
MISSED = "My knee says rain."
MISSED_DATED = "Fifty-fifty whether it rises at all by tomorrow."


@pytest.fixture()
def write(session, monkeypatch):
    pin_clock(monkeypatch, SUITE_NOW)

    def add(days_ago: float, content: str, **fields) -> int:
        entry = Entry(content=content, created_at=SUITE_NOW - timedelta(days=days_ago), **fields)
        session.add(entry)
        session.commit()
        return entry.id

    return add


def _guesses(client) -> dict:
    return client.get("/promises").json()["guesses"]


def _quotes(client, part: str = "due") -> list[str]:
    return [one["quote"] for one in _guesses(client)[part]]


def _mark(client, note: int, words: str):
    return client.post("/promises/guesses", json={"entry_id": note, "words": words})


def _say(client, guess_id: str, state: str):
    return client.post(f"/promises/guesses/{guess_id}", json={"state": state})


def _undo(client, said: dict):
    return client.post(f"/promises/guesses/{said['id']}/undo", json={"entry_id": said["entry_id"], "before": said["before"]})


def test_the_sentences_here_are_ones_the_reader_misses():
    assert promises_guess.read(MISSED, SUITE_NOW) is None and promises_guess.read(MISSED_DATED, SUITE_NOW) is None


def test_a_missed_guess_is_marked_and_asked_about_like_a_read_one(client, write):
    note = write(10, f"Walked home. {MISSED_DATED} Soup for tea.")
    assert _quotes(client) == []
    said = _mark(client, note, MISSED_DATED).json()
    assert said["state"] == "marked" and said["quote"] == MISSED_DATED
    assert _quotes(client) == [MISSED_DATED]
    assert _say(client, said["id"], "right").status_code == 200
    assert _quotes(client) == []


def test_one_with_no_day_waits_a_season_and_is_listed_until_then(client, write):
    note = write(1, MISSED)
    said = _mark(client, note, MISSED).json()
    assert said["due"] == (SUITE_NOW - timedelta(days=1) + promises_guess.UNDATED).date().isoformat()
    found = _guesses(client)
    assert found["due"] == [] and [one["quote"] for one in found["later"]] == [MISSED] and found["later_total"] == 1


@pytest.mark.parametrize("words", ["knee says", "MY KNEE  says rain", "My knee says rain. Soup"])
def test_part_of_the_sentence_is_enough(client, write, words):
    note = write(1, "Walked home. **My knee** says [rain](https://example.com/a). Soup for tea.")
    assert _mark(client, note, words).json()["state"] == "marked"


@pytest.mark.parametrize("words", ["Walked home. My knee says rain. Soup for tea.", "nowhere in it", "e", "...", "home"])
def test_words_that_are_not_one_sentence_mark_nothing(client, session, write, words):
    note = write(1, "Walked home. My knee says rain. Soup for tea at home.")
    assert _mark(client, note, words).status_code == 409
    assert promise_rows.marks(session) == {}


def test_a_mark_by_hand_is_taken_back(client, session, write):
    note = write(1, MISSED)
    said = _mark(client, note, MISSED).json()
    assert said["before"] is None
    assert _undo(client, said).json()["later"] == []  # a body: the page's `apiJson` reads one
    assert promise_rows.marks(session) == {} and _guesses(client)["later"] == []


@pytest.mark.parametrize("state", ["right", "wrong", "partly", "dropped"])
def test_taking_back_an_answer_leaves_a_hand_marked_guess_a_guess(client, write, state):
    note = write(10, MISSED_DATED)
    said = _mark(client, note, MISSED_DATED).json()
    assert _say(client, said["id"], state).status_code == 200
    assert _quotes(client) == []
    assert _say(client, said["id"], "clear").status_code == 200
    assert _quotes(client) == [MISSED_DATED]


def test_one_that_is_seen_and_left_is_not_asked_again(client, write, monkeypatch):
    note = write(10, MISSED_DATED)
    said = _mark(client, note, MISSED_DATED).json()
    client.post("/promises/guesses/asked", json={"ids": [said["id"]]})
    assert _quotes(client) == [MISSED_DATED]
    pin_clock(monkeypatch, SUITE_NOW + timedelta(days=1))
    assert _quotes(client) == [] and _guesses(client)["later"] == []


def test_one_marked_long_after_its_day_is_still_asked(client, write):
    note = write(300, MISSED_DATED)
    assert _mark(client, note, MISSED_DATED).status_code == 200
    assert _quotes(client) == [MISSED_DATED]


def test_a_read_guess_is_said_to_be_one_already(client, session, write):
    note = write(1, "I bet the fence takes 2 weeks.")
    said = _mark(client, note, "the fence takes").json()
    assert said["state"] == "waiting" and promise_rows.marks(session) == {}


def test_a_guess_read_wrongly_is_said_to_be_none_before_its_day(client, write):
    write(1, "I bet the fence takes 2 weeks.")
    (one,) = _guesses(client)["later"]
    assert _say(client, one["id"], "dropped").status_code == 200
    assert _guesses(client)["later"] == [] and _guesses(client)["later_total"] == 0
    assert _say(client, one["id"], "clear").status_code == 200
    assert [again["id"] for again in _guesses(client)["later"]] == [one["id"]]


def test_one_said_to_be_none_can_be_marked_again(client, write):
    note = write(1, "I bet the fence takes 2 weeks.")
    (one,) = _guesses(client)["later"]
    _say(client, one["id"], "dropped")
    said = _mark(client, note, "the fence takes").json()
    assert (said["state"], said["before"]) == ("marked", "dropped")
    assert _quotes(client, "later") == ["I bet the fence takes 2 weeks."]
    assert _say(client, said["id"], "dropped").status_code == 200
    assert _quotes(client, "later") == []


def test_what_is_a_promise_stays_one(client, session, write):
    note = write(1, "I told Lena I'd send her two photos.")
    refused = _mark(client, note, "two photos")
    assert refused.status_code == 409 and "Promises" in refused.json()["detail"]
    assert promise_rows.marks(session) == {}


def test_a_promise_set_aside_can_be_a_guess_and_come_back(client, write):
    note = write(1, "I told Lena I'd send her two photos")
    (row,) = client.get("/promises").json()["mine"]
    client.post(f"/promises/{row['id']}", json={"state": "dropped"})
    said = _mark(client, note, "two photos").json()
    assert said["before"] == "dropped" and len(_quotes(client, "later")) == 1
    assert client.get("/promises?state=dropped").json()["mine"] == []
    _undo(client, said)
    assert _quotes(client, "later") == [] and len(client.get("/promises?state=dropped").json()["mine"]) == 1


@pytest.mark.parametrize("fields", [{"is_private": True}, {"is_draft": True}, {"is_board": True}, {"is_deleted": True}, {"archived_at": SUITE_NOW}])
def test_a_note_that_asks_for_nothing_is_not_marked(client, session, write, fields):
    note = write(1, MISSED, **fields)
    assert _mark(client, note, MISSED).status_code in (404, 409)
    assert promise_rows.marks(session) == {}


def test_a_note_archived_since_is_not_asked_about(client, session, write):
    note = write(10, MISSED_DATED)
    _mark(client, note, MISSED_DATED)
    session.get(Entry, note).archived_at = SUITE_NOW
    session.commit()
    assert _quotes(client) == [] and _quotes(client, "later") == []


def test_a_mark_holds_none_of_the_words_and_goes_with_its_sentence(client, session, write):
    note = write(1, MISSED)
    _mark(client, note, MISSED)
    ((entry_id, key), (state, _at)) = next(iter(promise_rows.marks(session).items()))
    assert (entry_id, state) == (note, "guess") and "knee" not in key
    session.get(Entry, note).content = "Rewritten."
    session.commit()
    assert _quotes(client, "later") == []


def test_it_is_carried_in_an_export(client, session, write):
    note = write(1, MISSED)
    _mark(client, note, MISSED)
    carried = promise_rows.carried(session)[note]
    promise_rows.unmark(session, note, carried[0]["key"])
    promise_rows.take_in(session, note, carried)
    session.commit()
    assert _quotes(client, "later") == [MISSED]


def test_a_sentence_added_later_counts_from_its_edit(client, write):
    """`later` says the day it is asked, so a hand mark is dated as a read one is: from the date written over it."""
    note = write(200, f"20 June 2025\n{MISSED}")
    due = _mark(client, note, MISSED).json()["due"]
    read = promises.read.read_note("20 June 2025\nI bet the fence falls.", SUITE_NOW - timedelta(days=200))[0].due
    assert due == read.isoformat()


def test_a_long_list_of_those_to_come_is_cut_and_counted(client, write):
    for n in range(promises.LATER + 3):
        write(1, f"I bet fence {n} takes 2 weeks.")
    found = _guesses(client)
    assert (len(found["later"]), found["later_total"]) == (promises.LATER, promises.LATER + 3)


def test_the_answered_ones_still_count(client, write):
    for n in range(promises.SCORE_FROM):
        said = _mark(client, write(10 + n, f"My knee says rain in place {n} by tomorrow."), "my knee").json()
        _say(client, said["id"], "right")
    assert _guesses(client)["score"] == {"right": promises.SCORE_FROM, "wrong": 0, "partly": 0}


def test_undo_takes_only_a_word_a_mark_can_hold(client, session, write):
    said = _mark(client, write(1, MISSED), MISSED).json()
    assert _undo(client, said | {"before": "anything"}).status_code == 422
    assert {state for state, _ in promise_rows.marks(session).values()} == {"guess"}


def test_undo_gives_back_a_no(client, session, write):
    """Said to be none, marked again by a slip, and undone: it is none still."""
    note = write(1, MISSED)
    _say(client, _mark(client, note, MISSED).json()["id"], "dropped")
    said = _mark(client, note, MISSED).json()
    _undo(client, said)
    assert _guesses(client)["later"] == [] and [state for state, _ in promise_rows.marks(session).values()] == [said["before"]]


def test_one_answered_already_keeps_its_answer(client, write):
    note = write(30, "I bet the fence falls by tomorrow.")
    (one,) = _guesses(client)["due"]
    _say(client, one["id"], "right")
    said = _mark(client, note, "fence falls").json()
    assert (said["state"], said["before"]) == ("answered", "right") and _guesses(client)["due"] == []


def test_the_same_words_in_an_older_note_do_not_hide_it(client, write):
    """The id is the oldest note's; what is marked is the sentence of the note it was picked in."""
    write(2, "I bet the fence falls on 24 December 2031.")
    newer = write(1, "I bet the fence falls on 24 December 2031.")
    assert _mark(client, newer, "fence falls").json()["state"] == "waiting"


def test_a_question_can_be_one_too(client, write):
    note = write(1, "Rain by Friday, my knee asks?")
    assert _mark(client, note, "my knee").json()["state"] == "marked"


@pytest.mark.parametrize("line", ["# My knee says rain.", "> My knee says rain.", "```\nMy knee says rain.\n```"])
def test_what_is_not_the_persons_own_sentence_is_not_marked(client, write, line):
    answered = _mark(client, write(1, f"Walked home.\n{line}"), "knee says")
    assert answered.status_code == 409


def test_an_answered_guess_is_listed_with_its_answer_and_can_be_answered_again(client, write):
    """A blind trial marked one wrong by mistake: with Undo gone it was in no list."""
    said = _mark(client, write(3, MISSED_DATED), MISSED_DATED).json()
    _say(client, said["id"], "wrong")
    (one,) = _guesses(client)["told"]
    assert (one["id"], one["state"], one["past"], one["quote"]) == (said["id"], "wrong", True, MISSED_DATED)
    _say(client, said["id"], "right")
    assert [one["state"] for one in _guesses(client)["told"]] == ["right"]
    _say(client, said["id"], "clear")
    assert _guesses(client)["told"] == [] and _quotes(client) == [MISSED_DATED]
    _say(client, said["id"], "dropped")
    assert [one["state"] for one in _guesses(client)["told"]] == ["dropped"]


@pytest.mark.parametrize("words, days_ago", [
    ("The parcel comes {day}.", 6),
    ("The parcel comes {day}, {year}.", 6),
    ("City win yesterday.", 1),
])
def test_a_day_only_just_gone_is_not_next_years(words, days_ago):
    gone = SUITE_NOW - timedelta(days=days_ago)
    sentence = words.format(day=f"on {gone:%B} {gone.day}", year=gone.year)
    assert promises_guess.asked_on(sentence, SUITE_NOW) == gone.date()


def test_a_weekday_or_a_month_ahead_is_still_the_next_one():
    ahead = SUITE_NOW + timedelta(days=20)
    for sentence in (f"It lands on {ahead:%A}.", f"It lands on {ahead:%B} {ahead.day}."):
        assert promises_guess.asked_on(sentence, SUITE_NOW) >= SUITE_NOW.date()
