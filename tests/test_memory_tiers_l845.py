"""Tiered notebook memory on the one facts store (L-chat-845; design row in CHAT_PLAN "Tiered memory").

`UserPreference.tier` is core (in the persona, budgeted), recall (rides a turn only when it bears on the question) or
archive (kept, never sent). The Settings list moves a fact between tiers and the move undoes. No retention policy:
nothing is demoted or dropped on its own (L-chat-836 leaves that to the owner). Fake transport: no model runs.
"""

from __future__ import annotations

from tessellate.ai import memory
from tessellate.core.database import UserPreference


def _fact(session, text, tier="core", active=True):
    row = UserPreference(content=text, tier=tier, active=active)
    session.add(row)
    session.commit()
    return row


def test_only_core_facts_ride_the_persona(session):
    _fact(session, "Always answer in metric units.")
    _fact(session, "My dentist is Dr Okafor.", tier="recall")
    _fact(session, "I used to live in Leeds.", tier="archive")
    persona = memory.persona_with_memory(session, "base")
    assert "metric units" in persona and "Okafor" not in persona and "Leeds" not in persona


def test_a_recall_fact_rides_only_when_the_question_bears_on_it(session):
    _fact(session, "My dentist is Dr Okafor.", tier="recall")
    _fact(session, "My bike is a green Brompton.", tier="recall")
    line = memory.recalled_for(session, "when is my dentist appointment")
    assert "Okafor" in line and "Brompton" not in line
    assert memory.recalled_for(session, "what is the weather") == ""


def test_the_recall_block_is_budgeted_and_never_holds_archive_or_off_facts(session):
    for n in range(10):
        _fact(session, f"Garden fact {n}: " + "x" * 150, tier="recall")
    _fact(session, "Garden secret in the archive", tier="archive")
    _fact(session, "Garden fact switched off", tier="recall", active=False)
    line = memory.recalled_for(session, "tell me about my garden")
    assert len(line) <= memory.RECALL_BUDGET_CHARS + 200
    assert "archive" not in line and "switched off" not in line


def test_a_private_chat_recalls_nothing(session):
    from tessellate.core import private_turn

    _fact(session, "My dentist is Dr Okafor.", tier="recall")
    with private_turn.scope(True):
        assert memory.recalled_for(session, "my dentist") == ""


def test_the_tier_is_listed_changed_and_validated(client, session):
    row = _fact(session, "I prefer short answers.")
    listed = client.get("/memory").json()["preferences"]
    assert [p["tier"] for p in listed if p["id"] == row.id] == ["core"]
    moved = client.patch(f"/memory/{row.id}", json={"tier": "archive"})
    assert moved.json()["tier"] == "archive"
    refused = client.patch(f"/memory/{row.id}", json={"tier": "forever"})
    assert refused.status_code == 422
    assert client.get("/memory").json()["in_prompt"] == 0, "an archived fact leaves the prompt"



def test_a_recall_fact_reaches_the_ask_prompt_and_not_the_system_message(client, session):
    from tessellate.api import chat_service, chat_turn

    _fact(session, "My dentist is Dr Okafor.", tier="recall")
    prepared = chat_service._prepare(session, "when is my dentist appointment")
    assert "Okafor" in prepared["recalled"]
    messages = memory.with_recalled([{"role": "system", "content": "sys"}, {"role": "user", "content": "q"}], prepared["recalled"])
    assert "Okafor" in messages[-1]["content"] and messages[0]["content"] == "sys"
    assert chat_turn.memory is memory


def test_an_old_notebook_upgrades_every_memory_to_core(tmp_path) -> None:
    """The upgrade path: memories saved before tiers existed are core, as they always were."""
    import sqlite3

    from alembic import command

    from tessellate.core.database_manager import DatabaseManager, _ensure_alembic_baseline
    from tests.test_alembic_full_chain import _columns, _config

    db = tmp_path / "app.db"
    DatabaseManager(db)
    _ensure_alembic_baseline(db)
    command.downgrade(_config(db), "e4b8c2a6d1f3")
    assert "tier" not in _columns(db)["user_preferences"]
    with sqlite3.connect(db) as con:
        con.execute("INSERT INTO user_preferences (content, created_at, active, proposed, source) VALUES ('old rule', '2026-01-01', 1, 0, '')")
    command.upgrade(_config(db), "head")
    with sqlite3.connect(db) as con:
        assert con.execute("SELECT tier FROM user_preferences").fetchall() == [("core",)]


def test_the_archive_is_read_only_when_the_person_asks_for_it(session):
    """L-chat-1463: an archived fact stays out of an ordinary turn and rides one that asks for the archive."""
    _fact(session, "I used to live in Leeds.", tier="archive")
    assert memory.recalled_for(session, "where did I live before Leeds") == ""
    assert "Leeds" in memory.recalled_for(session, "what do my archived memories say about where I lived, Leeds")
    assert memory.recalled_for(session, "archived memories about the weather") == ""


def test_the_preference_tool_takes_a_tier(session):
    from tessellate.ai.tools import tool_learn

    out = tool_learn._save_user_preference(session, {"preference": "I used to live in Leeds.", "tier": "archive"})
    row = session.get(UserPreference, out["proposal"]["id"])
    assert row.tier == "archive"
    bad = tool_learn._save_user_preference(session, {"preference": "Another fact", "tier": "nonsense"})
    assert session.get(UserPreference, bad["proposal"]["id"]).tier == "core"
