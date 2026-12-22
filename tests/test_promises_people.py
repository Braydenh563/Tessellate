"""Promises with more than one person, and the day words that are also the kind of thing.

The owner's note, 2026-12-22: "I still need to buy Gene and Jayden a christmas present." came out under Gene alone as
"Buy and Jayden a present". The table holds both ways round, and the sentences that look like it and are not."""

from __future__ import annotations

from datetime import date, datetime, timedelta

import pytest

from tessellate.ai import promises_ask, promises_read
from tessellate.ai.promises_read import MINE, THEIRS
from tessellate.core.database import Entry
from tessellate.core import clock

#: A Tuesday.
WRITTEN = datetime(2026, 12, 22, 9, 0)
KNOWN = frozenset({"gene", "jayden", "sam", "priya", "tom"})
XMAS, EASTER, NEW_YEAR = date(2026, 12, 25), date(2027, 3, 28), date(2027, 1, 1)


def _read(text: str) -> list[tuple[str, tuple[str, ...], str]]:
    found = promises_read.read_note(text, WRITTEN, KNOWN)
    return [(line.side, (line.who, *getattr(line, "others", ())), line.what) for line in found if line.kind == "makes"]


BOTH = ("Gene", "Jayden")

#: (sentence, side, who, what)
PROMISES = [
    ("I still need to buy Gene and Jayden a christmas present.", MINE, BOTH, "Buy a christmas present"),
    ("I need to get a christmas present for Gene and Jayden.", MINE, BOTH, "Get a christmas present"),
    ("I need to buy Gene, Jayden and Sam a present.", MINE, ("Gene", "Jayden", "Sam"), "Buy a present"),
    ("I need to buy Gene, Jayden, and Sam a present.", MINE, ("Gene", "Jayden", "Sam"), "Buy a present"),
    ("I need to buy Gene & Jayden a present.", MINE, BOTH, "Buy a present"),
    ("I owe mum and dad a call.", MINE, ("mum", "dad"), "A call"),
    ("I'll ring my mum and dad.", MINE, ("my mum", "dad"), "Ring"),
    ("I need to buy the twins a present.", MINE, ("the twins",), "Buy a present"),
    ("I need to email Jayden's teacher about the trip.", MINE, ("Jayden's teacher",), "Email about the trip"),
    ("I owe Jayden's teacher a reply.", MINE, ("Jayden's teacher",), "A reply"),
    ("i still need to buy gene and jayden a christmas present.", MINE, ("Gene", "Jayden"), "Buy a christmas present"),
    ("Need to send Gene and jayden the photos.", MINE, ("Gene", "Jayden"), "Send the photos"),
    ("I need to buy Jayden a birthday present.", MINE, ("Jayden",), "Buy a birthday present"),
    ("I need to buy Gene Easter eggs.", MINE, ("Gene",), "Buy Easter eggs"),
    ("I need to buy Jayden a Friday shirt.", MINE, ("Jayden",), "Buy a Friday shirt"),
    ("I need to send Gene a new year card.", MINE, ("Gene",), "Send a new year card"),
    ("I need to get Gene and Jayden Christmas crackers.", MINE, BOTH, "Get Christmas crackers"),
    ("I told Gene and Jayden I'd take them to the pool.", MINE, BOTH, "Take them to the pool"),
    ("I promised Gene and Jayden a trip to the zoo.", MINE, BOTH, "Send a trip to the zoo"),
    ("Still owe Tom and Priya 40 for the tickets.", MINE, ("Tom", "Priya"), "40 for the tickets"),
    ("Borrowed Gene and Jayden's tent.", MINE, BOTH, "Give back the tent"),
    ("Borrowed a ladder from Sam and Priya.", MINE, ("Sam", "Priya"), "Give back a ladder"),
    ("I'll write the card for Gene and Jayden.", MINE, BOTH, "Write the card"),
    ("I'll send the photos to Gene, Sam and Priya.", MINE, ("Gene", "Sam", "Priya"), "Send the photos"),
    ("- [ ] Buy Gene and Jayden a present", MINE, BOTH, "Buy a present"),
    ("I need to send Gene the photos on Friday.", MINE, ("Gene",), "Send the photos"),
    ("Gene and Jayden will send me the photos.", THEIRS, BOTH, "Send me the photos"),
    ("Tom and Priya owe me 20 for lunch.", THEIRS, ("Tom", "Priya"), "20 for lunch"),
    ("Mum and Dad are bringing the chairs.", THEIRS, ("Mum", "Dad"), "Bring the chairs"),
    ("- Gene and Jayden to confirm the date", THEIRS, BOTH, "Confirm the date"),
    ("Still waiting on Sam and Priya for the budget.", THEIRS, ("Sam", "Priya"), "The budget"),
    ("Lent Gene and Jayden the lamp.", THEIRS, BOTH, "Give back the lamp"),
    ("Jayden's teacher will send the forms.", THEIRS, ("Jayden's teacher",), "Send the forms"),
]

#: Sentences that look like it and promise nobody anything.
NOT_PROMISES = [
    "Gene and Jayden came for christmas.",
    "Gene and Jayden will be ten in March.",
    "Should I buy Gene and Jayden a present?",
    "If Gene and Jayden come I'll need more chairs.",
    "I won't buy Gene and Jayden a present.",
    "Gene and Jayden like christmas presents.",
    "Mum and Dad are moving house.",
    "Christmas presents and Easter eggs are on sale.",
    "I need to buy a christmas present.",
    "Gene, Jayden and Sam are going to move to Leeds.",
    "The twins had a lovely Friday.",
    "Jayden's teacher is very kind.",
    "Gene and Jayden's birthday is in May.",
    "I doubt Gene and Jayden will send the photos.",
]


@pytest.mark.parametrize(("text", "side", "who", "what"), PROMISES)
def test_a_promise_to_one_or_more_people(text: str, side: str, who: tuple[str, ...], what: str) -> None:
    assert _read(text) == [(side, who, what)]


@pytest.mark.parametrize("text", NOT_PROMISES)
def test_what_promises_nobody(text: str) -> None:
    assert _read(text) == []


@pytest.mark.parametrize(
    ("text", "due", "guess"),
    [
        ("I still need to buy Gene and Jayden a christmas present.", XMAS, True),
        ("I need to buy Gene Easter eggs.", EASTER, True),
        ("I need to send Gene a new year card.", NEW_YEAR, True),
        ("I need to buy Jayden a birthday present.", None, False),
        ("I need to send Gene the photos on Friday.", date(2026, 12, 25), False),
        ("I need to send Gene the money for Christmas.", XMAS, False),
    ],
)
def test_the_day_word_that_is_a_kind_of_thing_is_only_a_guess_at_the_day(text: str, due: date | None, guess: bool) -> None:
    [line] = [line for line in promises_read.read_note(text, WRITTEN, KNOWN) if line.kind == "makes"]
    assert (line.due, line.guess) == (due, guess)


# -- across the notebook -------------------------------------------------------


@pytest.fixture
def write(session):
    def add(days_ago: float, content: str) -> int:
        note = Entry(content=content, created_at=clock.utc() - timedelta(days=days_ago))
        session.add(note)
        session.commit()
        return note.id

    return add


def _open(client, person: str = "") -> list[tuple[str, str]]:
    reply = client.get(f"/promises?person={person}").json()
    return [(p["person"]["name"], p["what"]) for p in reply["mine"]]


GIFT = "I still need to buy Gene and Jayden a christmas present."


def test_one_row_for_both_that_counts_for_each(client, session, write):
    write(1, GIFT)
    assert _open(client) == [("Gene and Jayden", "Buy a christmas present")]
    assert _open(client, "gene") == _open(client, "jayden") == _open(client)
    reply = client.get("/promises").json()
    assert [p["name"] for p in reply["mine"][0]["people"]] == ["Gene", "Jayden"]
    assert [(p["name"], p["count"]) for p in reply["people"]] == [("Gene", 1), ("Jayden", 1)]
    for name in BOTH:
        assert "christmas present" in promises_ask.answer(session, f"what do I owe {name}?")


def test_ticking_it_once_keeps_it_for_both(client, write):
    write(1, GIFT)
    [row] = client.get("/promises").json()["mine"]
    client.post(f"/promises/{row['id']}", json={"state": "done"})
    assert _open(client, "gene") == _open(client, "jayden") == []


def test_both_presents_bought_settles_it(client, write):
    write(2, GIFT)
    write(1, "Bought Gene and Jayden their presents.")
    assert _open(client) == []


def test_one_present_bought_leaves_the_other_open_and_says_why(client, session, write):
    """Each is a present of their own: buying one is not buying both, and dropping the row would lose the other."""
    write(2, GIFT)
    write(1, "Bought Gene's present.")
    assert _open(client) == [("Jayden", "Buy a christmas present")]
    assert _open(client, "gene") == []
    [row] = client.get("/promises").json()["mine"]
    assert [(d["name"], d["quote"]) for d in row["done_for"]] == [("Gene", "Bought Gene's present.")]
    write(0.5, "Bought Jayden's present.")
    assert _open(client) == []


def test_a_tick_made_before_names_were_read_as_both_stays(client, session, write):
    """A mark is kept under the sentence, so what was ticked stays ticked."""
    from tessellate.ai import promises
    from tessellate.repo import promises as rows

    note = write(1, GIFT)
    rows.mark(session, note, promises.key_of(GIFT), "done", clock.utc())
    session.commit()
    assert _open(client) == []
    assert [p["person"]["name"] for p in client.get("/promises?state=settled").json()["mine"]] == ["Gene and Jayden"]
