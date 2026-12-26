"""The numbers kept, over the app: Chat and Ask with no model, the sheet's routes, a note's Connections and the floors
(private, binned, draft and board notes are never read)."""

from __future__ import annotations

from datetime import datetime, timedelta

import pytest

from tessellate.ai import kept_numbers, kept_numbers_store
from tessellate.core import text_memo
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


def test_a_number_put_away_leaves_no_name_behind(book, app_state):
    book.put("/kept-numbers/away", json={"key": _key(book, "Dad BP"), "away": True})
    kept = kept_numbers_store.hidden()
    assert len(kept) == 1 and not any(word in kept[0] for word in ("blood", "pressure", "dad", "|"))


@pytest.fixture
def unread(monkeypatch):
    """Nothing read yet in a notebook too large to read while a page waits; the notes read are counted."""
    monkeypatch.setattr(kept_numbers_store, "AT_HAND", 3)
    behind, read = [], []
    monkeypatch.setattr(kept_numbers_store.jobs, "enqueue", lambda *a, **k: behind.append(k.get("dedupe_key")))
    whole = kept_numbers.readings_in
    monkeypatch.setattr(kept_numbers, "readings_in", lambda content, *a: read.append(content) or whole(content, *a))
    text_memo.forget()
    return behind, read


def test_a_question_about_no_number_reads_no_note(book, unread):
    behind, read = unread
    for question in ("who is Sam", "what is the capital of France", "where is my passport", "what is the wifi password"):
        _chat(book, question)
    assert (behind, read) == ([], [])


def test_a_cold_notebook_answers_from_the_notes_that_name_the_number(book, unread):
    behind, read = unread
    assert _chat(book, "what is dad's blood pressure")["text"].startswith("**Dad BP** was 139/86 on ")
    assert len(read) == 3 and all("BP" in line for line in read) and behind == ["numbers-warm"]


def test_a_number_in_too_many_unread_notes_is_left_to_the_older_readers(book, unread):
    behind, read = unread
    assert "**Boiler pressure** was" not in _chat(book, "what is the boiler pressure")["text"]
    assert (read, behind) == ([], ["numbers-warm"])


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
    monkeypatch.setattr(kept_numbers, "_READ", {})
    monkeypatch.setattr(kept_numbers_store, "AT_HAND", 3)
    behind = []
    monkeypatch.setattr(kept_numbers_store.jobs, "enqueue", lambda kind, func, *args, **named: behind.append((func, args)))
    assert _digest_numbers(session) == []
    #: It is read behind the page, as the page's own space, and the next one has it.
    [(func, args)] = behind
    func(*args)
    assert _digest_numbers(session)


def test_the_first_warm_reading_opens_no_shut_space(book, session, unlocked_vault, monkeypatch):
    from tessellate.ai import warm_reads
    from tessellate.core import deps
    from tessellate.core.database import Space

    space = _space(book, "Vault")
    for days in (9, 5, 2):
        _write(session, days, f"Weight 8{days}kg", workspace_id=space)
    session.get(Space, space).is_private = True
    session.commit()
    monkeypatch.setattr(kept_numbers, "_READ", {})
    monkeypatch.setitem(warm_reads._DONE, "ran", False)
    warm_reads.warm(deps.get_db().session)
    held = str(kept_numbers._READ)
    assert "Boiler" in held and "Weight 8" not in held


def test_no_model_rewords_a_reading(book, session):
    from tessellate.ai import day_digest

    line = [n for n in day_digest.compose(session, NOW)["lines"] if n["part"] == "numbers"]
    assert day_digest.refine(line, lambda _: pytest.fail("a reading went to a model")) == line


# --- the memory of what was read (review 2026-12-22) ------------------------------------------


def _space(client, name: str, **more) -> str:
    return client.post("/spaces", json={"name": name, **more}).json()["id"]


def test_an_erased_notebook_keeps_no_number(session, monkeypatch, app_state):
    from tests.test_erase_everything_991 import PASSWORD, here

    pin_clock(monkeypatch, NOW)
    book = here.__wrapped__(app_state)
    for days, text in [(9, "Sugar 5.1"), (5, "Sugar 5.6"), (2, "Sugar 5.3")]:
        _write(session, days, text)
    assert _labels(book) == ["Sugar"]
    assert book.post("/notebook/erase", json={"password": PASSWORD, "word": "DELETE"}).status_code == 200
    assert book.get("/kept-numbers").json() == {"numbers": [], "hidden": []}


def test_a_notebook_file_swapped_underneath_is_read_again(book, session):
    """A restore replaces the rows with no ORM write to count."""
    assert "Dad BP" in _labels(book)
    with session.get_bind().begin() as raw:
        raw.exec_driver_sql("DELETE FROM entries WHERE content LIKE 'Dad BP%'")
    assert _labels(book) == ["Boiler pressure"]
    assert not {i for i in kept_numbers._READ if i in {5, 6, 7}}, "and its words are forgotten"


def test_a_space_taken_out_of_all_spaces_takes_its_numbers_with_it(book, session):
    space = _space(book, "Gym")
    for days, text in [(9, "Bench press 60kg"), (5, "Bench press 62kg"), (2, "Bench press 65kg")]:
        _write(session, days, text, workspace_id=space)
    every = {"X-Workspace-ID": "all"}
    labels = lambda: [n["label"] for n in book.get("/kept-numbers", headers=every).json()["numbers"]]  # noqa: E731
    assert "Bench press" in labels()
    assert book.put(f"/spaces/{space}", json={"hidden_from_all": True}).status_code == 200
    assert "Bench press" not in labels()


def test_a_space_switch_reads_no_note_twice(book, session, monkeypatch):
    space = _space(book, "Gym")
    for days, text in [(9, "Bench press 60kg"), (5, "Bench press 62kg"), (2, "Bench press 65kg")]:
        _write(session, days, text, workspace_id=space)
    every, there = {"X-Workspace-ID": "all"}, {"X-Workspace-ID": space}
    book.get("/kept-numbers", headers=every)
    parsed: list[str] = []
    real = kept_numbers.readings_in
    monkeypatch.setattr(kept_numbers, "readings_in", lambda content, *on: parsed.append(content) or real(content, *on))
    for headers in (there, every, there):
        assert book.get("/kept-numbers", headers=headers).json()["numbers"]
    assert parsed == []


def test_at_hand_asks_whether_these_notes_were_read(book, session, monkeypatch):
    """Having read some notebook once says nothing of the notes on the page now."""
    kept_numbers_store.everything(session)
    assert kept_numbers_store.at_hand(session)
    monkeypatch.setattr(kept_numbers_store, "AT_HAND", 2)
    assert kept_numbers_store.at_hand(session)
    monkeypatch.setattr(kept_numbers, "_READ", {})
    assert not kept_numbers_store.at_hand(session)


def test_two_requests_at_once_each_get_their_own_space(book, session, monkeypatch):
    """The other request's read lands between this one's keeping its series and its answering."""
    from tessellate.core import deps

    space = _space(book, "Gym")
    for days, text in [(9, "Bench press 60kg"), (5, "Bench press 62kg"), (2, "Bench press 65kg")]:
        _write(session, days, text, workspace_id=space)

    def labels(place: str) -> list[str]:
        with deps.get_db().session() as own:
            own.info["workspace_id"] = place
            return [s.label for s in kept_numbers_store.everything(own)]

    kept, busy = kept_numbers_store._KEPT.put, []

    def put(key, value):
        kept(key, value)
        if not busy:
            busy.append(1)
            assert labels(space) == ["Bench press"]
        return value

    monkeypatch.setattr(kept_numbers_store._KEPT, "put", put)
    assert "Bench press" not in labels("default")


def test_a_sealed_note_leaves_no_line_of_itself(book, unlocked_vault):
    """The registry empties both memories (`core/text_memo.py`), and the next question reads what is left."""
    note = book.post("/entries", json={"content": "Weight 81kg"}).json()
    assert _labels(book)
    assert book.post(f"/entries/{note['id']}/privacy", json={"private": True}).status_code == 200
    assert not kept_numbers._READ and not len(kept_numbers_store._KEPT)
    assert "Weight" not in str(book.get("/kept-numbers").json())
