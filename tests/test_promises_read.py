"""What a sentence promises, read with no model (`ai/promises_read.py`).

Two tables of plain sentences: the ones that promise something, with who and what they are read as, and the ones that
look like it and do not. The second is the one that matters: a wrong line in somebody's list of what they owe is worse
than a missing one."""

from __future__ import annotations

from datetime import date, datetime

import pytest

from tessellate.ai import promises_read
from tessellate.ai.promises_read import MINE, THEIRS

#: A Tuesday.
WRITTEN = datetime(2026, 12, 8, 10, 0)


def _read(text: str, known: frozenset[str] = frozenset()) -> list[tuple[str, str, str]]:
    return [(line.side, line.who, line.what) for line in promises_read.read_note(text, WRITTEN, known) if line.kind == "makes"]


@pytest.mark.parametrize(
    ("text", "side", "who", "what"),
    [
        ("I told Lena I'd send her two case studies.", MINE, "Lena", "Send two case studies"),
        ("I promised Priya a written scope by the end of the week.", MINE, "Priya", "Send a written scope"),
        ("Promised to call Dad on Sunday.", MINE, "Dad", "Call"),
        ("I'll write the launch email for Priya", MINE, "Priya", "Write the launch email"),
        ("Need to ring the landlord back about the boiler.", MINE, "the landlord", "Ring back about the boiler"),
        ("I owe Mum a call.", MINE, "Mum", "A call"),
        ("Still owe Dan 40 for the tickets.", MINE, "Dan", "40 for the tickets"),
        ("Borrowed Dan's drill for the shelves.", MINE, "Dan", "Give back the drill"),
        ("Borrowed a ladder from Marcus.", MINE, "Marcus", "Give back a ladder"),
        ("Dan needs his drill back by Saturday.", MINE, "Dan", "Give back the drill"),
        ("Aisha asked me to look over her CV.", MINE, "Aisha", "Look over her CV"),
        ("- [ ] Email Tom about the invoice", MINE, "Tom", "Email about the invoice"),
        ("Coffee with Aisha. I said I'd write her a short paragraph.", MINE, "Aisha", "Write a short paragraph"),
        ("Tom will send over last year's booking numbers.", THEIRS, "Tom", "Send over last year's booking numbers"),
        ("- Tom to confirm the SMS budget", THEIRS, "Tom", "Confirm the SMS budget"),
        ("- [ ] Priya to rethink the footer", THEIRS, "Priya", "Rethink the footer"),
        ("Still waiting on Tom for the SMS budget.", THEIRS, "Tom", "The SMS budget"),
        ("Waiting for the landlord to fix the boiler.", THEIRS, "the landlord", "Fix the boiler"),
        ("Waiting to hear back from Lena about dates.", THEIRS, "Lena", "Reply about dates"),
        ("Tom hasn't replied about the second invoice.", THEIRS, "Tom", "Reply about the second invoice"),
        ("Tom still hasn’t paid the invoice", THEIRS, "Tom", "Pay the invoice"),
        ("Call with Lena at Northwind. She'll get back to me with dates.", THEIRS, "Lena", "Get back to me with dates"),
        ("Coffee with Aisha. She offered to introduce me to the museum people.", THEIRS, "Aisha", "Introduce me to the museum people"),
        ("Need to chase up the invoice from the plumber.", THEIRS, "the plumber", "Send the invoice"),
        ("Lent Marcus the Muji lamp.", THEIRS, "Marcus", "Give back the Muji lamp"),
        ("Lent my tent to Marcus.", THEIRS, "Marcus", "Give back my tent"),
        ("Jo owes me 25 for dinner.", THEIRS, "Jo", "25 for dinner"),
        ("The landlord said he'd send someone about the damp.", THEIRS, "The landlord", "Send someone about the damp"),
        ("My sister is going to book the restaurant.", THEIRS, "My sister", "Book the restaurant"),
        ("Dan texted, he needs the drill back.", MINE, "Dan", "Give back the drill"),
        ("Asked Tom for the booking numbers.", THEIRS, "Tom", "Send the booking numbers"),
        ("Grace will send the slides.", THEIRS, "Grace", "Send the slides"),
    ],
)
def test_a_plain_sentence_is_read_as_the_promise_it_makes(text: str, side: str, who: str, what: str) -> None:
    assert _read(text) == [(side, who, what)]


@pytest.mark.parametrize(
    "text",
    [
        "I need to write the cancellation copy",  # nobody on the other end: a task
        "Marcus will be forty in March.",
        "Marcus handed in his notice.",
        "Should I send Lena the case studies?",
        "If Tom will send the numbers we can start.",
        "I won't send Lena the case studies.",
        "Tom won't pay the deposit.",
        "Train to Porto on Tuesday.",
        "Lisbon to Porto takes three hours.",
        "Idea to share with everyone later.",
        "Decided to buy the Corolla.",
        "Subscriptions to cancel: streaming, the language app.",
        "Everyone will bring a dish.",
        "Portugal will show you what a sardine can be.",
        "It will help the clinic.",
        "This will save Tom an hour.",
        "> I'll send Lena the case studies",  # a quotation
        "# Tom to confirm the budget",  # a heading
        "```\nTom will send(data)\n```",
        "Book the study room for Tue 10-12",
        "Mum's birthday is 14 January. She mentioned wanting the Ottolenghi book.",
        "The weather will let up by Friday.",
        "Rain didn't stop the run.",
        "Friday to finish the deck.",
        "Never lend Marcus anything.",
    ],
)
def test_a_sentence_that_only_looks_like_one_says_nothing(text: str) -> None:
    assert _read(text) == []


@pytest.mark.parametrize(
    ("text", "due"),
    [
        ("I'll send Lena the deck by Friday.", date(2026, 12, 11)),
        ("Priya will send the services list on Monday.", date(2026, 12, 14)),
        ("I told Tom I'd call him tomorrow.", date(2026, 12, 9)),
        ("I'll send Lena the deck.", None),
        ("Tom will send last week's numbers.", None),  # a day gone by is what it is about, not when it is due
    ],
)
def test_the_day_is_read_on_the_notes_own_clock(text: str, due: date | None) -> None:
    assert [line.due for line in promises_read.read_note(text, WRITTEN) if line.kind == "makes"] == [due]


@pytest.mark.parametrize(
    ("text", "side", "who"),
    [
        ("Sent Priya the scope.", MINE, "Priya"),
        ("Finally gave Dan his drill back.", MINE, "Dan"),
        ("Priya signed off the service list", THEIRS, "Priya"),
        ("Tom approved the second invoice.", THEIRS, "Tom"),
        ("Got the dates from Lena.", THEIRS, "Lena"),
        ("Sender name approved", "", ""),
    ],
)
def test_the_sentence_that_ends_one_is_read_too(text: str, side: str, who: str) -> None:
    assert [(line.side, line.who) for line in promises_read.read_note(text, WRITTEN) if line.kind == "keeps"] == [(side, who)]


@pytest.mark.parametrize("text", ["Need to give it back.", "Have not sent Priya the scope.", "Tom hasn't approved it."])
def test_what_has_not_happened_ends_nothing(text: str) -> None:
    assert [line for line in promises_read.read_note(text, WRITTEN) if line.kind == "keeps"] == []


def test_a_name_the_notebook_knows_is_a_person_even_when_it_is_a_word() -> None:
    assert _read("Stone will send the forms.") == []
    assert _read("Stone will send the forms.", frozenset({"stone"})) == [(THEIRS, "Stone", "Send the forms")]


def test_a_tick_box_is_carried_with_its_line() -> None:
    lines = promises_read.read_note("Weekly\n\n- [x] Tom to approve the invoice\n- [ ] Priya to share the list", WRITTEN)
    assert [(line.who, line.box, line.at) for line in lines] == [("Tom", True, 2), ("Priya", False, 3)]


def test_two_spellings_of_one_person_share_a_key() -> None:
    assert promises_read.who_key("The landlord") == promises_read.who_key("my landlord") == "landlord"
