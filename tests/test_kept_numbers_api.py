"""The numbers kept, over the app: Chat and Ask with no model, the sheet's routes, a note's Connections and the floors
(private, binned, draft and board notes are never read)."""

from __future__ import annotations

from datetime import datetime, timedelta

import pytest

from tessellate.core.database import Entry
from tests._clock import pin_clock
from tests.test_chat_quiz_route_l283 import _chat

NOW = datetime(2026, 12, 21, 20, 0)


def _write(session, days: float, text: str, **more) -> Entry:
    at = NOW - timedelta(days=days)
    entry = Entry(content=text, created_at=at, updated_at=at, **more)
    session.add(entry)
    session.commit()
    return entry


@pytest.fixture
def book(client, session, monkeypatch):
    pin_clock(monkeypatch, NOW)
    for days, text in [(29, "Boiler pressure 1.2"), (18, "Boiler pressure 0.9 again"), (7, "Boiler pressure 0.8"), (0, "Boiler pressure 0.7")]:
        _write(session, days, text)
    for days, text in [(28, "Dad BP 148/92"), (20, "Dad BP 142/88"), (9, "Dad BP 139/86")]:
        _write(session, days, text)
    for days, text in [(6, "Rang the plumber, no answer"), (5, "Rent £900")]:
        _write(session, days, text)
    return client


def _labels(client) -> list[str]:
    return [n["label"] for n in client.get("/kept-numbers").json()["numbers"]]


def _key(client, label: str) -> str:
    return next(n["key"] for n in client.get("/kept-numbers").json()["numbers"] if n["label"] == label)


def test_chat_answers_from_the_readings_with_their_chart_and_their_notes(book):
    got = _chat(book, "how has the boiler pressure changed")
    assert got["text"].startswith("**Boiler pressure** went from 1.2 "), got["text"]
    assert [r["text"] for r in got["chart"][0]["chart"]["rows"]] == ["1.2", "0.9", "0.8", "0.7"]
    assert len(got["grounding"][0]["sentences"]) == 4


def test_chat_leaves_another_question_alone(book):
    assert "**Dad BP**" not in _chat(book, "what is a normal blood pressure")["text"]


def test_ask_answers_the_same(book):
    text = _chat(book, "what is dad's blood pressure", None)["text"]
    assert text.startswith("**Dad BP** was 139/86 on ")


def test_the_list_says_each_number_once_the_most_written_first(book):
    got = book.get("/kept-numbers").json()
    assert [(n["label"], n["count"], n["said"], n["day"]) for n in got["numbers"]] == [
        ("Boiler pressure", 4, "0.7", "2026-12-21"), ("Dad BP", 3, "139/86", "2026-12-12")]
    assert got["numbers"][0]["summary"] == "4 readings since 22 November: lowest 0.7 (today), highest 1.2 (22 November)."
    assert got["hidden"] == []


def test_one_number_is_whole_newest_first(book):
    got = book.get("/kept-numbers/one", params={"key": _key(book, "Dad BP")}).json()
    assert [r["said"] for r in got["readings"]] == ["139/86", "142/88", "148/92"]
    assert got["chart"]["rows"][0]["value2"] == 92
    assert got["text"].splitlines()[0] == "Dad BP"
    assert book.get("/kept-numbers/one", params={"key": "nothing|number"}).status_code == 404


@pytest.mark.parametrize("floor", [{"is_private": True}, {"is_deleted": True}, {"is_draft": True}, {"is_board": True}])
def test_a_note_not_to_be_read_gives_no_reading(book, session, floor):
    _write(session, 1, "Dad BP 199/111", **floor)
    assert "199/111" not in book.get("/kept-numbers").text
    assert "199/111" not in _chat(book, "what is dad's blood pressure")["text"]


def test_a_note_made_private_leaves_at_once(book, session):
    entry = _write(session, 1, "Dad BP 136/84")
    assert "136/84" in book.get("/kept-numbers").text
    entry.is_private = True
    session.commit()
    assert "136/84" not in book.get("/kept-numbers").text


def test_the_days_are_the_persons_own(book, session, monkeypatch):
    from tessellate.core import deps

    deps.get_config().set_preference("timezone", "Australia/Brisbane")
    _write(session, 1.2, "Dad BP 136/84")  # 15:12 UTC on the 20th: the 21st in Brisbane
    got = book.get("/kept-numbers/one", params={"key": _key(book, "Dad BP")}).json()
    assert got["readings"][0]["day"] == "2026-12-21"


def test_a_new_reading_is_worded_as_the_person_words_it_and_reads_back(book):
    key = _key(book, "Dad BP")
    assert book.post("/kept-numbers/line", json={"key": key, "typed": "131/80"}).json() == {"line": "Dad BP 131/80"}
    refused = book.post("/kept-numbers/line", json={"key": key, "typed": "fine"})
    assert refused.status_code == 422 and refused.json()["detail"] == "Type it as you usually do, like 139/86."
    book.post("/entries", json={"content": "Dad BP 131/80"})
    assert book.get("/kept-numbers/one", params={"key": key}).json()["count"] == 4


def test_a_number_put_away_is_gone_everywhere_and_comes_back(book):
    key = _key(book, "Dad BP")
    assert book.put("/kept-numbers/away", json={"key": key, "away": True}).json() == {"away": True}
    assert _labels(book) == ["Boiler pressure"]
    assert book.get("/kept-numbers").json()["hidden"] == [{"key": key, "label": "Dad BP"}]
    assert "**Dad BP** was" not in _chat(book, "what is dad's blood pressure")["text"]
    book.put("/kept-numbers/away", json={"key": key, "away": False})
    assert "Dad BP" in _labels(book)


def test_a_notes_connections_name_the_numbers_it_holds(book, session):
    entry = _write(session, 0, "Dad BP 136/84, ate well")
    got = book.get(f"/entries/{entry.id}/connections").json()
    assert got["numbers"] == [{"key": _key(book, "Dad BP"), "label": "Dad BP", "said": "136/84", "count": 4}]
    other = _write(session, 0, "Nothing to see")
    assert book.get(f"/entries/{other.id}/connections").json()["numbers"] == []


def test_a_chat_kept_draws_the_same_chart_again(book):
    from tessellate.api.conversation_drawn import chart_field

    events = _chat(book, "how has the boiler pressure changed")
    drawn = events["chart"][0]["chart"]
    kept = chart_field({**drawn, "script": "<b>"})["chart"]
    assert "script" not in kept and "total" not in kept
    assert kept["floor"] is True and kept["series"] == drawn["series"] and kept["source"] == drawn["source"]
    assert [(r["value"], r["text"]) for r in kept["rows"]] == [(r["value"], r["text"]) for r in drawn["rows"]]


def test_a_blood_pressure_keeps_both_its_numbers_and_a_count_keeps_its_total():
    from tessellate.api.conversation_drawn import chart_field

    kept = chart_field({"title": "Dad BP", "kind": "line", "by": "day", "floor": True,
                        "rows": [{"label": "2026-12-01", "value": 148, "value2": 92, "text": "148/92", "note": 4}]})["chart"]
    assert kept["rows"] == [{"label": "2026-12-01", "value": 148, "value2": 92, "text": "148/92"}]
    assert chart_field({"title": "t", "rows": [{"label": "a", "value": 2}, {"label": "b", "value": 3, "text": "x"}]})["chart"] == {
        "title": "t", "kind": "bar", "by": "", "rows": [{"label": "a", "value": 2}, {"label": "b", "value": 3}], "total": 5}


def _digest_numbers(session, now=NOW) -> list[str]:
    from tessellate.ai import day_digest

    return [line["text"] for line in day_digest.compose(session, now)["lines"] if line["part"] == "numbers"]


def test_the_digest_says_a_number_that_reached_a_new_end_and_no_other(book, session):
    assert _digest_numbers(session) == ["Boiler pressure: 0.7 today, the lowest of 4 readings."]
    assert _digest_numbers(session, NOW + timedelta(days=1)) == ["Boiler pressure: 0.7 yesterday, the lowest of 4 readings."]
    assert _digest_numbers(session, NOW + timedelta(days=2)) == []
    book.put("/kept-numbers/away", json={"key": _key(book, "Boiler pressure"), "away": True})
    assert _digest_numbers(session) == []


def test_the_digest_waits_for_no_large_first_reading(book, session, monkeypatch):
    from tessellate.ai import kept_numbers_store

    monkeypatch.setattr(kept_numbers_store, "_KEPT", {})
    monkeypatch.setattr(kept_numbers_store, "AT_HAND", 3)
    assert _digest_numbers(session) == []
    kept_numbers_store.everything(session)
    assert _digest_numbers(session)


def test_no_model_rewords_a_reading(book, session):
    from tessellate.ai import day_digest

    line = [n for n in day_digest.compose(session, NOW)["lines"] if n["part"] == "numbers"]
    assert day_digest.refine(line, lambda _: pytest.fail("a reading went to a model")) == line
