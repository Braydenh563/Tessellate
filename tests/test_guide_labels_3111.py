"""The Guide knows every button the app's own pages have (L-general-3111)."""

import importlib
import re

import pytest

from tessellate.ai import guide_labels, help_chat

importlib.import_module("tessellate.ai.composer")  # the composer registers its readers


def _ask(question: str, tab: str | None = None) -> str:
    return help_chat.offline_answer(question, tab)["content"]


def test_no_button_of_the_app_is_called_outside_the_app():
    lost = []
    for places in guide_labels.labels().values():
        words = places[0].words
        said = _ask(f"where is {words}?")
        if "outside the app" in said or "I don't have help on that" in said:
            lost.append(words)
    assert len(guide_labels.labels()) > 800, "the pages were not read"
    assert not lost


@pytest.mark.parametrize("question", ["where is Arrange?", "what does the Arrange menu do?", "Arrange", "where can I find Arrange"])
def test_a_button_is_placed_and_its_tooltip_says_what_it_does(question):
    said = _ask(question)
    assert "**Arrange**" in said and "on a board or map: align, distribute, order." in said.lower()


@pytest.mark.parametrize(("question", "place", "says"), [
    ("where can I find Panel layouts", "on a board or map", "save or switch panel layouts"),
    ("what does the Sort out button do", "in reminders", "keep, drop or reschedule each"),
])
def test_a_button_a_script_makes_is_known_by_its_tooltip(question, place, says):
    """These were "outside the app", or the note templates for the one word they share."""
    said = _ask(question).lower()
    assert place in said and says in said


def test_a_name_the_help_says_is_answered_by_the_help():
    assert _ask("where is Quick note?").startswith("It's in")


def test_the_open_tab_comes_first_and_a_long_list_is_cut():
    def first(tab):
        return guide_labels.find("where is Bold?", tab)[0].split("\n")[2]

    assert first("notes").startswith("- In Notes") and first("library").startswith("- On a board or map")
    assert guide_labels.find("where is Close?")[0].count("\n- ") == guide_labels.MAX_PLACES


def test_a_shortcut_is_not_part_of_a_name():
    assert not [key for key in guide_labels.labels() if re.search(r"ctrl\+", key)]
    assert guide_labels.find("where is Copy style?")


@pytest.mark.parametrize("question", ["what is love?", "what is the capital of France?", "where is the moon?"])
def test_the_world_is_still_outside(question):
    assert guide_labels.find(question) is None
    assert "outside the app" in _ask(question)
