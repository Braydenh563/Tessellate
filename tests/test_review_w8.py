"""What the review of the rewritten no-model answers found, each over the wordings of its kind."""

from __future__ import annotations

import pytest

from tests.test_followups_3671_1227 import notebook  # noqa: F401  (the fixture)

NOTES = [
    (12, "Theo's side project launches on 26 January. Theo and Jan are testing it"),
    (11, "IT ticket: the printer on floor 2 is jamming, ask IT for a new drum"),
    (10, "We walked it off in the park"),
    (3, "Ran 5k in 29:40"),
]


@pytest.mark.parametrize("ask", ["show me IT notes", "show me my IT notes", "find IT notes", "what did I write about IT"])
def test_a_name_in_capitals_that_is_a_small_word_is_looked_for(notebook, ask):  # noqa: F811
    got = notebook(NOTES)(ask)[0]
    assert "printer" in got and "Nothing matched" not in got, got


@pytest.mark.parametrize("first", ["what did I write about IT", "can you fly me to Mars", "cheese"])
@pytest.mark.parametrize("then", ["total them", "which is cheapest", "which is newest"])
def test_a_refusal_or_one_quoted_note_is_not_a_list(notebook, first, then):  # noqa: F811
    got = notebook(NOTES)(first, then)[1]
    assert "only the one" not in got, got


PROJECTS = [
    (25, "Projects\n- Harlow: client portal\n- Orchid: reporting rebuild"),
    (20, "Harlow\nTheo leads it, Jan tests."),
    (19, "Orchid\nJan leads it, Theo helps."),
    (40, "Did 5k in 29:40. Jan leads the running club"),
]


def test_the_other_one_of_a_list_is_asked_about_or_named(notebook):  # noqa: F811
    cold = notebook(PROJECTS)("what are my projects", "who leads the other one")[1]
    assert cold.startswith("Which one do you mean: Harlow or Orchid?"), cold
    picked = notebook([])("what are my projects", "who leads Harlow", "who leads the other one")[2]
    assert "Jan leads it" in picked and "running club" not in picked, picked
