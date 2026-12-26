"""L-chat-1652: "list my people" reads the Atlas people (Entity rows of kind person), with or without a model."""

from __future__ import annotations

import datetime as dt

from tessellate.ai import tool_say, tool_say_lists, tools
from tessellate.ai.tools.tool_table import TOOLS
from tessellate.core.database import Entity, EntityMention
from tessellate.entry import manager


def _people(session):
    a = manager.create_entry(session, "# Lunch\n\nMet Sam Lee and Mara.")
    b = manager.create_entry(session, "# Walk\n\nSam Lee again.")
    session.commit()
    for name, kind, notes in (("Sam Lee", "person", (a, b)), ("Mara", "person", (a,)), ("Harbor project", "project", (b,))):
        e = Entity(name=name, kind=kind)
        session.add(e)
        session.flush()
        session.add_all(EntityMention(entity_id=e.id, entry_id=n.id) for n in notes)
    session.add(Entity(name="Old name", kind="person", merged_into=1))
    session.commit()


def test_the_tool_lists_people_by_mentions_and_skips_merged_ones(ai_client, session):
    _people(session)
    got = tools.execute_tool(session, "list_entities", {"kind": "person"})
    assert [(r["name"], r["notes"]) for r in got["entities"]] == [("Sam Lee", 2), ("Mara", 1)]
    assert [r["name"] for r in tools.execute_tool(session, "list_entities", {})["entities"]][:1] == ["Sam Lee"]


def test_the_say_names_them_and_an_empty_notebook_says_none(ai_client, session):
    assert "no people" in tool_say.say("list_entities", tools.execute_tool(session, "list_entities", {"kind": "person"}), {"kind": "person"})["text"].lower()
    _people(session)
    said = tool_say.say("list_entities", tools.execute_tool(session, "list_entities", {"kind": "person"}), {})["text"]
    assert "Sam Lee" in said and "Harbor" not in said


def test_list_my_people_is_a_read_route_for_each_wording():
    from tessellate.ai import reading

    assert "list_entities" in TOOLS
    now = dt.datetime(2026, 11, 12, 10, 0)
    for text in ("list my people", "who are my people", "show me the people in my notes", "which people do I know"):
        assert reading.read(text, now=now).tool == "list_entities", text
    assert tool_say_lists.read_args("list_entities", "list my people") == {"kind": "person"}


def test_chat_and_ask_with_no_model_list_the_people(client, session):
    from tests.test_composer_route_688 import _ask

    _people(session)
    for ask in ("list my people", "who are my people"):
        for kw in ({"notes_only": True, "use_tools": False}, {}):
            text = _ask(client, ask, **kw)["text"]
            assert "Sam Lee" in text and "Mara" in text and "Harbor" not in text, (ask, kw, text[:200])
