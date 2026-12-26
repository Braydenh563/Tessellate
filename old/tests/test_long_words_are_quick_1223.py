"""Text of one long run (spaces, brackets, digits) is read in one pass by the readers a note or a request reaches.

Each of these took a quarter of a second to a second on 6,000 characters, and four times that on twice as many.
Counted against the same reader on a quarter of the text, so a slow machine is slow at both.
"""

from __future__ import annotations

import time

import pytest

from tessellate.ai import proofread, taxonomy
from tessellate.api import typed_line
from tessellate.entry import meetings, people_names
from tessellate.repo import bookmarks, contacts

READERS = {
    "sentence starts": (proofread._raise_sentences, "\n"),
    "bookmark excerpt": (bookmarks.excerpt_of, "(http://"),
    "contact number": (lambda text: contacts._holds(text + "x"), "1"),
    "decisions on a line": (meetings._split_inline, "\t"),
    "category name": (lambda text: taxonomy._NAME_SPLIT.split(text), " "),
    "typed line": (typed_line._GIVEN.findall, "“"),
    "typed links": (typed_line._GIVEN.findall, "[["),
}


def _best(read, text: str) -> float:
    took = []
    for _ in range(3):
        began = time.perf_counter()
        read(text)
        took.append(time.perf_counter() - began)
    return min(took)


@pytest.mark.parametrize("name", READERS)
def test_a_long_run_costs_its_length_and_no_more(name):
    read, unit = READERS[name]
    long = _best(read, unit * 24_000)
    assert long < max(0.05, 9 * _best(read, unit * 6_000)), f"{name}: {long * 1000:.0f} ms"


def test_what_they_read_is_as_it_was():
    assert proofread._raise_sentences("go. then\nstop, now? yes") == "Go. Then\nStop, now? Yes"
    assert meetings._split_inline("ship v1.2 and Ben tests it;\t, and hire") == ["ship v1.2", "Ben tests it", "hire"]
    assert bookmarks.excerpt_of('See [the guide](https://x.example/a "Guide") now') == "See the guide now"
    assert people_names._opens('he left. ') and people_names._opens("- [x] ") and not people_names._opens("we saw ")
    assert people_names._after_verb("I called ") and not people_names._after_verb("I called")
