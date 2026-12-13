"""Templates from Chat (L-chat-289, the owner 2026-12-05: "can I make new
templates and workshop them with the chat").

Make one with its sections, add or remove a section, read it back, delete
it: each a card that waits for Confirm with an Undo, with or without a model
(the agent's `propose_act` runs the same acts). Built-ins are the page's and
stay in Settings."""
from __future__ import annotations

from datetime import datetime

import pytest

from tessellate.ai import acts, template_acts
from tessellate.core import deps

NOW = datetime(2026, 3, 10, 9, 0)
MAKE = "make a template called Lab report with sections Aim, Method and Results"


def _saved() -> dict[str, str]:
    return {t["name"]: t["content"] for t in deps.get_config().get_preference("custom_templates", []) or []}


def _do(session, sentence: str) -> dict:
    planned = acts.preview(session, acts.parse(sentence, NOW))
    if "card" not in planned:
        return planned
    done = acts.run(session, planned["card"]["steps"])
    session.commit()
    return {**planned, "done": done}


@pytest.mark.parametrize(("said", "name", "sections"), [
    (MAKE, "Lab report", ["Aim", "Method", "Results"]),
    ("create a new template named Weekly review: wins, blockers, next week", "Weekly review", ["Wins", "Blockers", "Next week"]),
    ("please make a template for Book notes", "Book notes", []),
])
def test_the_reader_takes_the_name_and_sections(said, name, sections):
    parsed = template_acts.read(said)
    assert parsed == {"intent": "make_template", "name": name, "sections": sections}, parsed


def test_make_saves_a_heading_per_section(session):
    done = _do(session, MAKE)
    assert done["done"]["ok"], done
    assert _saved()["Lab report"] == "## Aim\n\n## Method\n\n## Results\n"


def test_add_and_remove_a_section(session):
    _do(session, MAKE)
    _do(session, "add a section called Discussion to the Lab report template")
    assert _saved()["Lab report"].rstrip().endswith("## Discussion"), _saved()
    _do(session, "remove the section Method from the Lab report template")
    assert "Method" not in _saved()["Lab report"] and "## Results" in _saved()["Lab report"], _saved()


def test_show_reads_it_back_and_writes_nothing(session):
    _do(session, MAKE)
    shown = _do(session, "show the Lab report template")
    assert "card" not in shown and "## Aim" in shown["line"], shown


def test_undo_puts_the_template_back(session):
    _do(session, MAKE)
    done = _do(session, "add a section called Discussion to the Lab report template")["done"]
    acts.run(session, done["undo"])
    assert _saved()["Lab report"] == "## Aim\n\n## Method\n\n## Results\n"


def test_a_builtin_is_changed_in_settings(session):
    said = _do(session, "add a section called Mood to the Journal template")
    assert "card" not in said and "built-in" in said["line"] and "Settings" in said["line"], said


def test_an_unknown_template_names_the_saved_ones(session):
    _do(session, MAKE)
    said = _do(session, "delete the Garden template")
    assert "card" not in said and "Lab report" in said["line"], said


def test_the_guide_says_chat_makes_templates():
    """Reads the Guide topic's text because standing order 13 moves help with the feature."""
    from tessellate.ai import help_chat

    body = next(t["body"] for t in help_chat.HELP_TOPICS if t["id"] == "templates")
    assert "make a template called" in body and "add a section called" in body
