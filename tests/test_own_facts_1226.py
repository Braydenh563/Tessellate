"""A fact about the person that nothing read holds is never made up. Found with a real 1.5B model on 2026-12-26: "when is
my passport due for renewal", with no such note, was answered "Saturday 26 December 2026" (the day it was asked) in Chat
and "June 26, 2027" in Agent, with no warning under either."""

from __future__ import annotations

from datetime import date

import pytest

from tessellate.ai import own_facts
from tests.test_chat_general_1226 import SURFACES, _events, _said, notebook  # noqa: F401  # the fixture

TODAY = date(2026, 12, 26)
BOOTS = "Snowdon trip: carry the new boots, start at Pen-y-Pass at 7am"
VET = "Rex: clinic on King Street, Tuesday 5 January at 3pm"

MADE_UP = [
    ("when is my passport due for renewal", "The notes indicate that the passport is due for renewal on Saturday 26 December 2026."),
    ("when is my passport due for renewal", "Your passport is due for renewal in 6 months. It's set to expire on June 26, 2027."),
    ("when is my passport due for renewal", "Your passport is due for renewal on the next available date that is not already taken by a holiday."),
    ("when is my passport due for renewal", "It seems your passport is due soon, with a trip planned. The travel note mentions Snowdon."),
    ("what is my blood type", "Your blood type is O positive."),
    ("how much did I pay for the car", "You paid 4,500 pounds for the car."),
    ("what's my passport number", "Your passport number is 533401372."),
    ("where did I park", "You parked on level three."),
    ("who is my dentist", "Your dentist is Dr Patel."),
    #: Asked when, it told of another note, with no time in it and no word of the passport (the running app, the same day).
    ("when does my passport run out?", "It looks like you've noted your upcoming trip to Snowdon."),
    ("what day is my dentist", "You have a trip planned with new boots."),
]
STANDS = [
    ("when is my passport due for renewal", "Nothing in your notes mentions a passport.", [BOOTS]),
    ("when is my passport due for renewal", "I could not find your passport's date. Do you want to add a note about it?", [BOOTS]),
    ("when does the vet see my dog", "Rex is at the clinic on Tuesday 5 January at 3pm.", [VET]),
    ("where do I start my walk", "You start at Pen-y-Pass at 7am.", [BOOTS]),
    ("when is my passport due for renewal", "Your passport runs out on 3 May 2027.", ["Passport: runs out 3 May 2027"]),
    ("how can I improve my sleep", "Keep one bedtime, and leave screens alone for 60 minutes before it.", [BOOTS]),
    ("what should I cook for my sister", "Try a lasagne for 4.", [BOOTS]),
    ("teach me the quadratic equation", "The formula has 2 roots.", [BOOTS]),
    ("when is my passport due for renewal", "Your passport is due on 3 May 2027.", ["ID book: runs out 3 May 2027"]),
    ("when does the vet see my dog", "Rex is at the clinic on Tuesday.", [VET]),
    ("when is my bike service", "Once the new boots are worn in.", [BOOTS]),
    ("when do I set off", "Early in the morning, from Pen-y-Pass.", [BOOTS]),
    ("how many notes do I have", "You have 96 notes.", ['{"count": 96}']),
]


@pytest.mark.parametrize("question, answer", MADE_UP)
def test_a_fact_nothing_read_holds_is_made_up(question, answer):
    assert own_facts.made_up(question, answer, [BOOTS], TODAY)
    assert own_facts.made_up(question, answer, [], TODAY)


@pytest.mark.parametrize("question, answer, read", STANDS)
def test_an_honest_or_a_read_answer_stands(question, answer, read):
    assert not own_facts.made_up(question, answer, read, TODAY)


@pytest.mark.parametrize("surface", ["chat", "agent"])
def test_the_app_puts_its_own_line_in_place_of_it(notebook, fake_ollama, surface):  # noqa: F811
    fake_ollama.librarian_reply = f"Your passport is due for renewal on {date.today():%-d %B %Y}."
    said = _said(_events(notebook, "when is my passport due for renewal", **SURFACES[surface]))
    assert "is due for renewal" not in said
    assert "couldn't find any" in said


@pytest.mark.parametrize("surface", ["chat", "agent"])
def test_a_true_answer_is_left_as_written(notebook, fake_ollama, surface):  # noqa: F811
    notebook.post("/entries", json={"content": "Passport: runs out on 3 May 2027"})
    fake_ollama.librarian_reply = "Your passport runs out on 3 May 2027."
    assert "3 May 2027" in _said(_events(notebook, "when is my passport due for renewal", **SURFACES[surface]))


def test_the_same_day_of_another_year_is_not_today():
    """"Due in a year" goes to the model with its date, which made an answer of today's date look read."""
    assert own_facts._states_today("Renew it on 26 December 2026.", date(2026, 12, 26))
    for said in ("26 December.", "December 26th.", "26th December"):
        assert own_facts._states_today(f"Renew it on {said}", date(2026, 12, 26))
    assert not own_facts._states_today("in a year: Sunday 26 December 2027", date(2026, 12, 26))


PAGE = "https://plumber-payments.example/record/85"
KNOWN = "Sam charged 85 pounds: https://sam.example/bill. Heatwise: www.heatwise.co.uk"


@pytest.mark.parametrize("answer, left", [
    (f"You paid £85.\n\n<{PAGE}>", "You paid £85."),
    ("You paid £85. If you need more help, visit my link at **plumber.co.uk**.", "You paid £85."),
    ("You paid £85, see https://plumber.example/x for it.", "You paid £85 for it."),
    (f"You paid £85, on [the record]({PAGE}).", "You paid £85, on the record."),
    (f"Your reference is at {PAGE} and the warranty runs two years.", "Your reference is and the warranty runs two years."),
    (f"Paid. ![bill]({PAGE})", "Paid."),
    (f"| Who | Site |\n| --- | --- |\n| Sam | {PAGE} |", "| Who | Site |\n| --- | --- |\n| Sam | |"),
])
def test_a_web_address_nothing_read_holds_is_taken_out(answer, left):
    assert own_facts.without_made_up_links(answer, [KNOWN]) == left


@pytest.mark.parametrize("answer", [
    "You paid £85.\n\nIt is on https://sam.example/bill.",
    "Use `https://sam.example/bill` for it. Or \"https://heatwise.co.uk\", or __https://sam.example/bill__.",
    "Book it at https://heatwise.co.uk/. Visit heatwise.co.uk too.",
    "The Node.js talk is in notes.md, at sam@plumber.com.",
    "You are learning Socket.IO with Priya. You booked Sam through Checkatrade.com. Your course uses ASP.NET.",
    "```python\nif x:\n    r = get('https://api.foo.com/v2', timeout=5)\n```",
    "1. Sam sam-made.com\n2. Ann",
])
def test_what_was_read_and_what_is_no_link_stay(answer):
    assert own_facts.without_made_up_links(answer, [KNOWN]) == answer


@pytest.mark.parametrize("surface", ["chat", "agent"])
def test_no_answer_from_the_notes_ends_on_a_page_that_is_not_there(notebook, fake_ollama, surface):  # noqa: F811
    fake_ollama.librarian_reply = f"The boiler was serviced in March by Heatwise.\n\n<{PAGE}>"
    said = _final(notebook, "who serviced my boiler", surface)
    assert "plumber-payments" not in said and "Heatwise" in said


def _final(client, asked, surface, **more):  # noqa: ANN001, ANN003
    events = _events(client, asked, **SURFACES[surface], **more)
    finals = [e["text"] for e in events if e.get("type") == "answer_final"]
    return finals[-1] if finals else "".join(e.get("delta", "") for e in events if e.get("type") == "answer")


@pytest.mark.parametrize("asked, history", [
    ("who serviced my boiler", [{"question": "their page is https://docs.example/a, remember that", "answer": "Noted."}]),
    ("which page has my boiler rules", []),
    ("I want to read about the boiler rules online", []),
])
def test_a_page_they_gave_or_asked_for_stays(notebook, fake_ollama, asked, history):  # noqa: F811
    fake_ollama.librarian_reply = "Heatwise serviced the boiler in March: https://docs.example/a"
    assert "docs.example" in _final(notebook, asked, "chat", history=history)
