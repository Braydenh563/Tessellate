"""The one repair, where a line is typed outside the composer (L-chat-3247): the search box, the "[[" and "@" menus and
the note pickers, a reminder and a date, the Guide. Each asks `api/typed_line.py` or runs under its `minding`."""

from __future__ import annotations

import json

import pytest

from tests import _typo_lines as lines


@pytest.fixture(scope="module")
def book(tmp_path_factory):  # noqa: ANN001, ANN201
    client, session, close = lines.notebook(tmp_path_factory.mktemp("surfaces"))
    for name in ("Priya Shah", "Bronwen Ellis"):
        made = client.post("/contacts", json={"name": name})
        assert made.status_code == 201
    yield client, session
    close()


def _search(client, q: str) -> tuple[list, str]:  # noqa: ANN001
    got = client.get("/search", params={"q": q, "hybrid": False}).json()
    return [(h["kind"], h["id"]) for h in got["hits"]], got["corrected"]


@pytest.mark.parametrize(("typed", "clean"), [
    ("ykoto", "kyoto"),
    ("carservice", "car service"),
    ("runninglog", "running log"),
    ("harborpricing", "harbor pricing"),
    ("wifi passwrod", "wifi password"),
])
def test_the_search_box_finds_what_was_meant_and_says_so(book, typed: str, clean: str) -> None:  # noqa: ANN001
    client, _ = book
    found, said = _search(client, typed)
    assert found and found[0] == _search(client, clean)[0][0]
    assert said.lower() == clean


@pytest.mark.parametrize("typed", ["kyoto", "kyo", "harbor", "priya", '"ykoto"', "tag:wrok"])
def test_the_search_box_leaves_a_word_that_finds_something_and_an_operator(book, typed: str) -> None:  # noqa: ANN001
    assert _search(book[0], typed)[1] == ""


def _near(client, q: str) -> dict:  # noqa: ANN001
    return client.get("/search", params={"q": q, "kind": "note", "ids_only": True, "near": True}).json()


@pytest.mark.parametrize(("typed", "read"), [
    ("ykoto", "kyoto"), ("carservice", "car service"), ("Pryia", "Priya"), ("Brownen", "Bronwen"), ("japan tirp", "japan trip"),
])
def test_a_menu_of_names_gets_the_name_that_was_meant(book, typed: str, read: str) -> None:  # noqa: ANN001
    assert _near(book[0], typed)["read"] == read


@pytest.mark.parametrize("typed", ["Bronwyn", "Sarah", "Theo", "Monday", "xylophone", "denti", "kyoto", "tag:x"])
def test_a_menu_of_names_leaves_another_name_a_word_and_half_a_word(book, typed: str) -> None:  # noqa: ANN001
    """"Bronwyn" is somebody else, not Bronwen."""
    assert _near(book[0], typed)["read"] == ""


def test_the_notes_filter_box_stays_literal(book) -> None:  # noqa: ANN001
    got = book[0].get("/search", params={"q": "ykoto", "kind": "note", "ids_only": True}).json()
    assert got["ids"] == [] and got["read"] == ""


@pytest.mark.parametrize(("typed", "text"), [
    ("remind me to cal mum tomorow at 5pm", "Call mum"),
    ("ring dentsit next tuseday at 9am", "Ring dentist"),
    ("email Brownen tomorow at 9am", "Email Bronwen"),
    ("email Bronwyn tomorow at 9am", "Email Bronwyn"),
])
def test_a_typed_reminder_is_read_against_the_notebook(book, typed: str, text: str) -> None:  # noqa: ANN001
    assert book[0].post("/reminders/parse", json={"text": typed}).json()["text"] == text


@pytest.mark.parametrize(("typed", "clean"), [
    ("tomorow 3pm", "tomorrow 3pm"), ("next tuseday", "next tuesday"), ("in 2 dyas", "in 2 days"), ("fridya", "friday"), ("nxt week", "next week"),
])
def test_a_typed_date_is_the_day_that_was_meant(client, typed: str, clean: str) -> None:  # noqa: ANN001
    """"tomorow 3pm" was three o'clock today: the time was read and the day was not."""
    read = [client.post("/reminders/when", json={"text": t}) for t in (typed, clean)]
    assert [r.status_code for r in read] == [200, 200]
    assert read[0].json() == read[1].json()


def _guide(client, question: str) -> dict:  # noqa: ANN001
    with client.stream("POST", "/help/ask/stream", json={"question": question}) as got:
        return [json.loads(line) for line in got.iter_lines() if line.strip()][-1]


def test_the_guide_says_how_it_read_a_question_with_one_press_to_ask_as_typed(book) -> None:  # noqa: ANN001
    client, _ = book
    typed = "how do i exprot my notes"
    said = _guide(client, typed)
    assert "how do i export my notes" in said["content"].split("\n")[0]
    assert said["asks"][0] == f"As typed: {typed}" and said["asks_to"] == "guide"
    clean = _guide(client, "how do i export my notes")
    assert said["content"].endswith(clean["content"]) and "As typed" not in str(clean.get("asks"))
    again = _guide(client, f"As typed: {typed}")
    assert "export my notes”" not in again["content"] and "As typed" not in str(again.get("asks"))
