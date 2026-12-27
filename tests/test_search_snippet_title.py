"""Source text: the marking runs in the browser only, so its two calls are read from search.js.

A result's quoted line does not start by saying the title again.

The row draws the title on one line and the quote under it; a note whose first
line is its title ("Flights") read "Flights / Flights Out to Lisbon...".
"""

from __future__ import annotations

import pytest

from tests._app_js import app_js_text

from tessellate.search import engine


def row(title: str, body: str) -> dict:
    return {"title": title, "body": body}


@pytest.mark.parametrize(
    "body",
    [
        "Flights\n\nOut to Lisbon, back from Porto.",
        "# Flights\n\nOut to Lisbon, back from Porto.",
        "---\ntype: note\n---\nFlights\nOut to Lisbon, back from Porto.",
        "\n\nflights\nOut to Lisbon, back from Porto.",
    ],
)
def test_the_title_line_is_not_quoted_again(body):
    assert engine._own_snippet(row("Flights", body), ["lisbon"]) == "Out to Lisbon, back from Porto."


def test_a_word_found_only_in_the_title_quotes_the_text_under_it():
    assert engine._own_snippet(row("Flights", "Flights\nSeats 14A."), ["flights"]) == "Seats 14A."


def test_a_first_line_that_only_begins_with_the_title_is_kept_whole():
    body = "Flights to Lisbon are booked.\nSeats 14A."
    assert engine._own_snippet(row("Flights", body), ["lisbon"]).startswith("Flights to Lisbon are booked.")


def test_a_note_that_is_only_its_title_still_quotes_something():
    assert engine._own_snippet(row("Flights", "Flights"), ["flights"]) == "Flights"


def test_the_finder_marks_the_typed_words_in_titles_and_quotes():
    js = app_js_text()
    #: The server names the words that matched (`matched`), so one respelled is marked too.
    assert 'findOrder.title(hit.title || "(untitled)", words), 70, hit.matched)' in js
    assert "hit.matched || null," in js
