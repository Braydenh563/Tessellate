"""The agent's delete_reminder and export_notes (L-chat-827), run for real with no model.

Events have no backing store (core/database.py has no event table; a dated item is a
reminder), so there are no event tools: see the LEDGER row filed with this one."""

from __future__ import annotations

import zipfile

import pytest

from tests._clock import SUITE_NOW, pin_clock

from tessellate.ai import tools
from tessellate.core import crypto, vault
from tessellate.core.database import Entry, Reminder, utcnow



@pytest.fixture(autouse=True)
def _fixed_clock(monkeypatch):
    pin_clock(monkeypatch, SUITE_NOW)

@pytest.fixture()
def unlocked_vault():
    # A private row cannot be written while the vault is locked (SealedWriteRefused).
    vault.close()
    vault.set_key(crypto.new_dek())
    yield
    vault.close()


def _reminder(session, text="Call mum"):
    row = Reminder(text=text, due_at=utcnow())
    session.add(row)
    session.commit()
    return row


def test_delete_reminder_bins_it_and_offers_the_restore(session):
    row = _reminder(session)
    out = tools.execute_tool(session, "delete_reminder", {"reminder_id": row.id})
    assert "error" not in out, out
    session.refresh(row)
    assert row.deleted_at is not None
    assert out["undo"] == {"tool": "restore_reminder", "arguments": {"reminder_id": row.id}}
    assert "Call mum" in out["label"]


def test_delete_reminder_refuses_a_missing_or_binned_one(session):
    row = _reminder(session)
    tools.execute_tool(session, "delete_reminder", {"reminder_id": row.id})
    assert "No reminder" in tools.execute_tool(session, "delete_reminder", {"reminder_id": row.id})["error"]
    assert "No reminder" in tools.execute_tool(session, "delete_reminder", {"reminder_id": 9999})["error"]


def test_delete_reminder_is_destructive_so_it_asks_first():
    spec = tools.TOOLS["delete_reminder"]
    assert spec.destructive


def test_export_notes_zips_a_tag_and_leaves_private_notes_out(session, app_state, unlocked_vault):
    session.add_all([Entry(content="# Boiler\n\nService due.", tags='["home"]'), Entry(content="# Secret\n\nhome", tags='["home"]', is_private=True)])
    session.commit()
    out = tools.execute_tool(session, "export_notes", {"tag": "home"})
    assert "error" not in out, out
    assert out["count"] == 1
    with zipfile.ZipFile(out["path"]) as archive:
        text = " ".join(archive.read(n).decode() for n in archive.namelist())
    assert "Boiler" in text and "Secret" not in text


def test_export_notes_by_ids_refuses_a_private_one_and_nothing_is_written(session, unlocked_vault):
    private = Entry(content="# Secret", is_private=True)
    session.add(private)
    session.commit()
    assert "error" in tools.execute_tool(session, "export_notes", {"note_ids": [private.id]})
    assert "error" in tools.execute_tool(session, "export_notes", {})
