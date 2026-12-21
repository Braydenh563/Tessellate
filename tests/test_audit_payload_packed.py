"""
L-general-1571 and 1563: a note's body in an audit payload is stored compressed, and every reader still gets the text.

The rows `before` and `after` hold a whole body that `entries` and `entry_revisions` hold too; packing the long strings
cuts the column without a reader changing. Undo, replay, the history read and the private-event filter are checked
across the round trip, and a row written before the change reads back as it was.
"""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, select, text

from tessellate.core import events, packed_payload
from tessellate.core.database import Base
from tessellate.core.database_models_more import AuditLog
from tessellate.entry import manager

ROOT = Path(__file__).resolve().parents[1]
BODY = ("The pond needs a pump before spring, and the liner a patch where the heron stood. " * 30).strip()


def _stored(session, row_id: int) -> str:
    return session.connection().execute(text("SELECT payload FROM audit_log WHERE id = :i"), {"i": row_id}).scalar()


def test_pack_round_trips_and_leaves_short_text_and_the_callers_dict_alone():
    payload = {"before": {"content": BODY, "tags": ["a"]}, "after": {"content": "short"}, "n": 3, "private": False}
    packed = packed_payload.pack(payload)
    assert packed["before"]["content"] == {packed_payload.MARK: packed["before"]["content"][packed_payload.MARK]}
    assert packed["after"]["content"] == "short" and packed["n"] == 3
    assert payload["before"]["content"] == BODY
    assert packed_payload.unpack(packed) == payload


def test_text_that_does_not_shrink_stays_plain():
    noise = "".join(chr(33 + (i * 7919) % 90) for i in range(400))
    assert packed_payload.pack({"x": noise}) == {"x": noise} or len(json.dumps(packed_payload.pack({"x": noise}))) < len(noise)


def test_a_created_and_edited_note_stores_far_less_and_reads_back_whole(session):
    entry = manager.create_entry(session, BODY, category_name="Garden", tags=["garden"])
    session.commit()
    manager.update_entry(session, entry, content=BODY + " And the net.")
    session.commit()
    rows = list(session.scalars(select(AuditLog).where(AuditLog.entity_id == entry.id).order_by(AuditLog.id)))
    assert any((row.payload or {}).get("after", {}).get("content") == BODY for row in rows)
    for row in rows:
        stored = _stored(session, row.id)
        if BODY[:40] in json.dumps(row.payload):
            assert BODY[:40] not in stored
            assert len(stored) < len(BODY) // 2


def test_undo_and_replay_work_across_the_packed_rows(session):
    entry = manager.create_entry(session, BODY, category_name="Garden", tags=["garden"])
    session.commit()
    mark = session.scalar(select(AuditLog.id).order_by(AuditLog.id.desc()).limit(1)) or 0
    with events.acting_as("system:librarian"):
        manager.update_entry(session, entry, content=BODY + " Rewritten by the model.")
    session.commit()
    done = events.undo(session, "system:librarian", since_id=mark, apply=True)
    session.commit()
    session.refresh(entry)
    assert done["undone"] == 1 and entry.content == BODY
    state = events.replay(session, "entry", entry.id)
    assert state["content"] == BODY


def test_the_private_event_filter_still_reads_a_top_level_flag(session):
    row = AuditLog(action="purged", entity_type="entry", entity_id=999, payload={"private": True, "before": {"content": BODY}})
    session.add(row)
    session.commit()
    from tessellate.repo import audit

    kept = {r.id for r in session.scalars(audit.not_private(select(AuditLog)))}
    assert row.id not in kept


def test_a_row_written_before_the_change_reads_back_unchanged(session):
    session.connection().execute(
        text("INSERT INTO audit_log (action, entity_type, entity_id, actor, payload, created_at) VALUES ('edited', 'entry', 1, 'user', :p, '2026-01-01')"),
        {"p": json.dumps({"before": {"content": BODY}, "after": {"content": BODY + "!"}})},
    )
    row = session.scalars(select(AuditLog).order_by(AuditLog.id.desc()).limit(1)).one()
    assert row.payload["before"]["content"] == BODY


def _config(db: Path) -> Config:
    config = Config(str(ROOT / "alembic.ini"))
    config.set_main_option("script_location", str(ROOT / "migrations"))
    config.set_main_option("sqlalchemy.url", f"sqlite:///{db}")
    return config


def test_the_migration_packs_old_rows_and_the_downgrade_restores_them(tmp_path):
    db = tmp_path / "old.db"
    engine = create_engine(f"sqlite:///{db}")
    Base.metadata.create_all(engine)
    engine.dispose()
    plain = [{"before": {"content": BODY + str(i), "tags": ["x"]}, "after": {"content": BODY + str(i) + "!"}} for i in range(5)]
    con = sqlite3.connect(db)
    for i, payload in enumerate(plain):
        con.execute(
            "INSERT INTO audit_log (action, entity_type, entity_id, actor, payload, created_at) VALUES ('edited', 'entry', ?, 'user', ?, '2026-01-01')",
            (i + 1, json.dumps(payload)),
        )
    con.execute("INSERT INTO audit_log (action, entity_type, entity_id, actor, payload, created_at) VALUES ('tagged', 'entry', 9, 'user', NULL, '2026-01-01')")
    con.commit()
    before_size = sum(len(r[0]) for r in con.execute("SELECT payload FROM audit_log WHERE payload IS NOT NULL"))
    con.close()
    config = _config(db)
    command.stamp(config, "c1f3a5e7b9d2")
    command.upgrade(config, "head")
    con = sqlite3.connect(db)
    packed = [r[0] for r in con.execute("SELECT payload FROM audit_log WHERE payload IS NOT NULL ORDER BY id")]
    assert sum(len(p) for p in packed) < before_size // 2
    assert all(packed_payload.MARK in p for p in packed)
    assert con.execute("SELECT payload FROM audit_log WHERE entity_id = 9").fetchone() == (None,)
    con.close()
    command.downgrade(config, "c1f3a5e7b9d2")
    back = [json.loads(r[0]) for r in sqlite3.connect(db).execute("SELECT payload FROM audit_log WHERE payload IS NOT NULL ORDER BY id")]
    assert back == plain


def test_an_edit_stores_its_after_against_its_before():
    after = BODY + " One more line about the net."
    payload = {"before": {"content": BODY}, "after": {"content": after}}
    packed = packed_payload.pack(payload)
    assert packed["after"]["content"].get("ref") == 1
    assert len(packed["after"]["content"][packed_payload.MARK]) < len(packed["before"]["content"][packed_payload.MARK])
    assert packed_payload.unpack(packed) == payload
