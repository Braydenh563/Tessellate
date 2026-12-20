"""Ledger L-general-646: an AI tool call leaves no note text in the audit log for a private note.

`audit_log.detail` held `<tool> <arguments>`: an `edit_note` or `create_note` carried the note's new text, in a clear
column the history sealing never reaches. The writer keeps no arguments for a private note (or one in a private space),
sealing a note scrubs the rows made before it, and a migration scrubs the rows already in a database.
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest
from alembic.migration import MigrationContext
from alembic.operations import Operations
from alembic.script import ScriptDirectory
from sqlalchemy import text

from tessellate.ai import tools
from tessellate.core import vault
from tessellate.core.database_models_more import AuditLog
from tessellate.core.database import Entry, Space
from tessellate.entry import manager

SECRET = "Quillfeather vault code 77412"
ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(autouse=True)
def open_vault(session):
    vault.close()
    vault.create(session, "test-passphrase")
    session.commit()
    yield
    vault.close()


def _tool_rows(session):
    return session.query(AuditLog).filter(AuditLog.action == "ai_tool").order_by(AuditLog.id).all()


def _details(session):
    return [r.detail or "" for r in _tool_rows(session)]


def test_a_call_refused_on_a_private_note_logs_no_words(client, session):
    note = client.post("/entries", json={"content": "plain start"}).json()
    privacy = client.post(f"/entries/{note['id']}/privacy", json={"private": True})
    assert privacy.status_code == 200
    out = tools.execute_tool(session, "edit_note", {"note_id": note["id"], "content": SECRET})
    assert "private" in out["error"]
    assert all("Quillfeather" not in d for d in _details(session))


def test_a_call_on_a_public_note_keeps_its_arguments_for_the_log(client, session):
    note = client.post("/entries", json={"content": "plain start"}).json()
    tools.execute_tool(
        session, "edit_note", {"note_id": note["id"], "content": "Pine Ridge tee times"}
    )
    assert any("Pine Ridge tee times" in d for d in _details(session))


def test_a_call_on_a_note_in_a_private_space_logs_no_words(client, session):
    session.add(Space(id="vault", name="Vault", is_private=True))
    entry = Entry(content="plain start", workspace_id="vault")
    session.add(entry)
    session.commit()
    out = tools.execute_tool(session, "edit_note", {"note_id": entry.id, "content": SECRET})
    assert "error" not in out, out
    assert all("Quillfeather" not in d for d in _details(session))
    assert "edit_note (private note)" in _details(session)


def test_making_a_note_private_scrubs_the_rows_made_before(client, session):
    note = client.post("/entries", json={"content": "plain start"}).json()
    tools.execute_tool(session, "edit_note", {"note_id": note["id"], "content": SECRET})
    assert any("Quillfeather" in d for d in _details(session))
    privacy = client.post(f"/entries/{note['id']}/privacy", json={"private": True})
    assert privacy.status_code == 200
    session.expire_all()
    assert all("Quillfeather" not in d for d in _details(session))
    assert any(d.startswith("edit_note") for d in _details(session))


def test_a_note_the_call_made_is_found_by_its_result_and_scrubbed(client, session):
    out = tools.execute_tool(session, "create_note", {"content": SECRET})
    assert any("Quillfeather" in d for d in _details(session))
    privacy = client.post(f"/entries/{out['id']}/privacy", json={"private": True})
    assert privacy.status_code == 200
    session.expire_all()
    assert all("Quillfeather" not in d for d in _details(session))


def _run_migration(session):
    versions = ROOT / "migrations" / "versions"
    path = next(versions.glob("*_scrub_private_tool_details.py"))
    spec = importlib.util.spec_from_file_location("scrub_tools_mig", path)
    mig = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mig)
    with Operations.context(MigrationContext.configure(session.connection())):
        mig.upgrade()
    session.expire_all()


def test_the_migration_scrubs_old_rows_skips_malformed_ones_and_is_idempotent(client, session):
    private = client.post("/entries", json={"content": "x"}).json()
    public = client.post("/entries", json={"content": "y"}).json()
    client.post(f"/entries/{private['id']}/privacy", json={"private": True})
    old = [
        f"edit_note {json.dumps({'note_id': private['id'], 'content': SECRET})}",
        f'edit_note {{"note_id": {private["id"]}, "content": "{SECRET} and a long tail that the old writer cut off mid-wo',  # truncated JSON
        f"tag_note {json.dumps({'note_ids': [public['id'], private['id']], 'add': ['Quillfeather']})}",
        f"edit_note {json.dumps({'note_id': public['id'], 'content': 'Pine Ridge public words'})}",
        "edit_note {not json at all",
    ]
    for detail in old:
        manager.log_action(session, "ai_tool", "chat", detail=detail, actor="ai:edit_note")
    session.commit()
    _run_migration(session)
    first = _details(session)
    assert all("Quillfeather" not in d for d in first)
    assert any("Pine Ridge public words" in d for d in first)
    assert "edit_note {not json at all" in first
    _run_migration(session)
    assert _details(session) == first


def test_there_is_one_alembic_head():
    from alembic.config import Config

    cfg = Config(str(ROOT / "alembic.ini"))
    cfg.set_main_option("script_location", str(ROOT / "migrations"))
    assert len(ScriptDirectory.from_config(cfg).get_heads()) == 1


def test_the_table_scan_finds_no_canary_after_sealing(client, session):
    note = client.post("/entries", json={"content": "plain start"}).json()
    tools.execute_tool(session, "edit_note", {"note_id": note["id"], "content": SECRET})
    client.post(f"/entries/{note['id']}/privacy", json={"private": True})
    hits = session.execute(
        text(
            "SELECT count(*) FROM audit_log WHERE CAST(detail AS TEXT) LIKE '%Quillfeather%' OR CAST(payload AS TEXT) LIKE '%Quillfeather%'"
        )
    ).scalar()
    assert hits == 0


def test_a_scrubbed_row_keeps_how_the_call_was_made(client, session):
    """L-general-783: a call made by pressing a card or an undo says so after it is scrubbed, as a fresh private row does."""
    note = client.post("/entries", json={"content": "plain start"}).json()
    tools.execute_tool(session, "edit_note", {"note_id": note["id"], "content": SECRET}, how="card pressed")
    assert any(d.endswith("(card pressed)") for d in _details(session))
    client.post(f"/entries/{note['id']}/privacy", json={"private": True})
    session.expire_all()
    assert [d for d in _details(session) if d.startswith("edit_note")] == ["edit_note (private note) (card pressed)"]
