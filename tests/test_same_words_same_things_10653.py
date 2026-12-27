"""The same words typed into Find, the Library and the Timeline find the same things (L-general-10650 to 10653,
L-timeline-10650): one reader of the words, one match over the whole notebook, each page's own kinds taken from it."""

from __future__ import annotations

from datetime import datetime, timedelta

import pytest

from tests.test_private_spaces_round2 import _in, _lock, _signed_in, _space, _unlock

from tessellate.core import deps, spacelock
from tessellate.core.database import Bookmark, Document, Entry, Reminder, Space
from tessellate.search import engine, query

NOW = datetime(2026, 12, 27, 9)


@pytest.fixture
def notebook(client):
    long = "Kitchen plans.\n" + "Tiles and paint and a new worktop. " * 80
    september = datetime.combine(query.typed("lisbon september").since, datetime.min.time())  # whichever day this runs
    with deps.get_db().session() as s:
        s.add(Space(id="attic", name="Attic", hidden_from_all=True))
        s.add_all([
            Entry(content=long + "The boiler is on the outside wall.", created_at=NOW - timedelta(days=9)),
            Entry(content="Boiler service booked with Dana", created_at=NOW - timedelta(days=3)),
            Entry(content="Lisbon flights", created_at=september + timedelta(days=11)),
            Entry(content="Lisbon trams", created_at=september - timedelta(days=99)),
            Entry(content="Zebrafinch boiler ledger", workspace_id="attic", created_at=NOW - timedelta(days=2)),
            Document(title="House manual", content="How the boiler is lit", created_at=NOW - timedelta(days=5)),
            Reminder(text="Call about the boiler", due_at=NOW + timedelta(days=2)),
            Bookmark(url="https://example.org/boilers", title="Boiler prices"),
        ])
        s.commit()
    client.headers["X-Workspace-Id"] = "all"
    return client


def find(client, q):
    return client.get("/search", params={"q": q, "limit": 50}).json()


def library(client, q):
    got = client.get("/library", params={"q": q}).json()
    return {("bookmark" if i["kind"] == "link" else i["kind"], i["id"]) for i in got["items"] if i["kind"] != "activity"}, got


def timeline(client, q):
    got = client.get("/timeline", params={"q": q, "days": 0, "limit": 300}).json()
    return {(i["kind"], i["id"]) for i in got["rows"]}, got


# --- one reading ---------------------------------------------------------------------------------------------------

@pytest.mark.parametrize(("words", "kind", "about"), [
    ("reminders about the boiler", "reminder", "boiler"),
    ("documents about boiler", "document", "boiler"),
    ("my photos of Lisbon", "image", "Lisbon"),
    ("chats with Dana", "chat", "Dana"),
    ("voice notes about rent", "recording", "rent"),
])
def test_a_kind_said_first_narrows_to_it(words, kind, about):
    asked = query.typed(words, NOW)
    assert (asked.filters["kind"], asked.subject) == ([kind], about)


@pytest.mark.parametrize("words", ["reminders", "boiler reminders", "the documents", "map reading", "reminders about"])
def test_a_kind_that_is_the_subject_narrows_nothing(words):
    assert query.typed(words, NOW).filters["kind"] == []


@pytest.mark.parametrize("words", ["lisbon september", "Lisbon September", "lisbon in september", "lisbon sept"])
def test_a_bare_month_is_read_as_that_month(words):
    asked = query.typed(words, NOW)
    assert (asked.subject.lower(), str(asked.since), str(asked.until), asked.unsure) == ("lisbon", "2026-09-01", "2026-09-30", False)


@pytest.mark.parametrize("words", ["theresa may", "the long march", "april smith"])
def test_a_month_that_may_be_a_name_is_a_date_only_when_nothing_says_the_words(words):
    assert query.typed(words, NOW).unsure


@pytest.mark.parametrize("words", ["may", '"lisbon september"', "decemberists tour"])
def test_a_month_alone_or_quoted_is_a_word(words):
    assert not query.typed(words, NOW).when_phrase


def test_a_name_that_is_a_month_brings_no_other_month(client):
    with deps.get_db().session() as s:
        s.add_all([Entry(content="Theresa May speech"), Entry(content="Theresa rang", created_at=datetime(2026, 5, 4))])
        s.commit()
    assert [h["title"] for h in find(client, "theresa may")["hits"]] == ["Theresa May speech"]


def test_a_question_to_chat_is_still_read_as_a_sentence():
    assert query.understand("what did sam say to june", NOW).since is None


# --- one match -----------------------------------------------------------------------------------------------------

def test_the_whole_match_is_what_find_lists(notebook):
    with deps.get_db().session() as s:
        for words in ("boiler", "boiler service", "lisbon september", "reminders about the boiler", "gardn boiler", "bo", "dana prices"):
            found = {(h.kind, h.source, h.ref_id) for h in engine.search(s, words, limit=200)}
            assert engine.matches(s, words).keys == found, words


def test_letters_inside_a_title_find_it_when_no_word_does(notebook):
    """What the Library's own box did, and the one engine did not."""
    assert [h["title"] for h in find(notebook, "anual")["hits"]] == ["House manual"]
    assert find(notebook, "ouse zzzz")["hits"] == []


def test_a_kind_with_nothing_to_say_falls_back_and_says_so(notebook):
    got = find(notebook, "recordings about the boiler")
    assert got["hits"] and any("recording" in line for line in got["notices"])


def test_a_note_called_what_was_typed_still_leads(client):
    with deps.get_db().session() as s:
        s.add_all([Entry(content="Documents for the visa\nPassport, photo"), Document(title="Visa letter", content="visa")])
        s.commit()
    assert [h["title"] for h in find(client, "documents for the visa")["hits"]] == ["Documents for the visa", "Visa letter"]


# --- the same things in all three ----------------------------------------------------------------------------------

WORDS = ["boiler", "boiler service", "boilr", "lisbon september", "lisbon in september", "reminders about the boiler", "documents about boiler", "bo", "anual"]
IN_LIBRARY = {"note", "document", "board", "map", "bookmark", "chat", "file", "image", "recording"}


@pytest.mark.parametrize("words", WORDS)
def test_the_library_lists_what_find_finds(notebook, words):
    hits = find(notebook, words)["hits"]
    found = {(h["kind"], h["id"]) for h in hits if h["kind"] in IN_LIBRARY}
    assert hits, "nothing found is nothing compared"
    assert library(notebook, words)[0] == found


@pytest.mark.parametrize("words", WORDS)
def test_the_timeline_lists_what_find_finds(notebook, words):
    here = {"note": "note", "board": "board", "map": "board", "document": "document", "reminder": "reminder"}
    found = {(here[h["kind"]], h["id"]) for h in find(notebook, words)["hits"] if h["kind"] in here}
    rows, got = timeline(notebook, words)
    assert rows == found
    assert got["total"] == len(found)


@pytest.mark.parametrize("words", ["zebrafinch", "boiler"])
def test_a_hidden_space_is_in_no_page_and_no_count(notebook, words):
    want = {"zebrafinch": (0, 0, 0), "boiler": (5, 4, 4)}[words]
    _nowhere_but(notebook, words, "zebrafinch", want)


def _nowhere_but(client, words, secret, want):
    """`secret` is in no answer, and Find, the Library and the Timeline each count only what they show."""
    found, (_, shelf), (_, feed) = find(client, words), library(client, words), timeline(client, words)
    assert secret not in str([found["hits"], found["nearest"], found["corrected"], shelf["items"], feed]).lower()
    made = sum(n for kind, n in shelf["found"].items() if kind != "activity")
    assert (found["total"], made, feed["total"]) == want
    assert (sum(found["found"].values()), shelf["everywhere"], feed["everywhere"]) == (want[0],) * 3


def test_a_locked_private_space_is_in_no_page_no_count_and_no_reading(client):
    _signed_in(client)
    try:
        space = _space(client)
        _unlock(client)
        for text in ("The boathouse boiler", "Boathouse keys"):
            assert client.post("/entries", json={"content": text}, headers=_in(space)).status_code < 300
        assert client.post("/entries", json={"content": "Boiler service"}, headers=_in("default")).status_code < 300
        assert library(client, "boathouse")[1]["everywhere"] is not None
        _lock(client)
        for headers in ("all", "default"):
            client.headers["X-Workspace-Id"] = headers
            _nowhere_but(client, "boiler", "boathouse", (1, 1, 1))
            #: A slip one letter from the locked word is not put right to it: that would say it is there.
            for words in ("boathouse", "boathouze", "boathouse keys"):
                _nowhere_but(client, words, "xx" if words == "boathouse" or "keys" in words else "boathouse", (0, 0, 0))
    finally:
        spacelock.close_all()
