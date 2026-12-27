"""L-chat-424: "what are my notes about bread" is the list, and the count says the loose match the list holds."""

from __future__ import annotations

from tests import _anything_eval as ev
from tests.test_composer_kinds_382 import _on_the_eval_day, notebook  # noqa: F401

_BREAD = (
    "# Sourdough starter\n\nBread needs a starter, feed it daily.",
    "# Bread flour order\n\nOrder bread flour from the mill.",
    "# Weekend bake\n\nBaking bread on Sunday, rye bread and a white loaf.",
)


def _said(client, question: str) -> str:
    return ev.said_of(ev.stream(client, question))[0]


def test_what_are_my_notes_about_is_the_list_and_the_count_adds_up(notebook):  # noqa: F811
    from fastapi.testclient import TestClient

    from tessellate.api.app import create_app
    from tessellate.entry import manager

    for text in _BREAD:
        manager.create_entry(notebook, text)
    notebook.commit()
    client = TestClient(create_app())
    listed = _said(client, "What are my notes about bread")
    assert listed.startswith("I found four notes about “bread”.") and "Banana bread" in listed
    #: What was written about it is told as a piece since L-chat-8503, with no count in it: the count is asked for by name.
    assert "rye bread and a white loaf" in _said(client, "what did I write about bread")
    counted = _said(client, "how many notes do I have about bread")
    #: "Banana bread" names bread: counted with the rest since L-general-3263, so the two counts are one.
    assert counted.startswith("You have 4 notes about bread.")
