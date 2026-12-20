"""L-general-665/666/667: every excerpt writer and reader follows the L-609 rule; the scrub migration's edges."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest
from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import text

from tessellate.ai import learning
from tessellate.api import routes_inbox
from tessellate.core.database import AuditLog, Entry, Space

SECRET = "Zanzibarsecret golf membership number 99812"
MIG = Path(__file__).resolve().parents[1] / "migrations" / "versions" / "d4b7e2a9c6f1_scrub_private_excerpts.py"


def _note(session, **kw):
    entry = Entry(content=kw.pop("content", "plain words"), **kw)
    session.add(entry)
    session.flush()
    return entry


def _excerpt_of(session, made):
    return (session.get(AuditLog, made.id).payload or {}).get("excerpt")


@pytest.mark.parametrize("kind", ["wrong_fact", "pin_fact", "confirm_insight"])
def test_record_drops_the_excerpt_for_a_private_note(session, kind):
    entry = _note(session, is_private=True)
    made = learning.record(session, kind=kind, subject={"entry_id": entry.id}, excerpt=SECRET)
    assert _excerpt_of(session, made) is None
    assert "Zanzibarsecret" not in json.dumps(session.get(AuditLog, made.id).payload)


def test_record_drops_the_excerpt_for_a_note_in_a_private_space(session):
    session.add(Space(id="sp-priv", name="Vault", is_private=True))
    entry = _note(session, workspace_id="sp-priv")
    made = learning.record(session, kind="wrong_fact", subject={"entry_id": entry.id}, excerpt=SECRET)
    assert _excerpt_of(session, made) is None


def test_record_keeps_the_excerpt_for_a_public_note(session):
    entry = _note(session)
    made = learning.record(session, kind="pin_fact", subject={"entry_id": entry.id}, excerpt="tee times")
    assert _excerpt_of(session, made) == "tee times"


def test_record_without_a_note_keeps_its_excerpt(session):
    made = learning.record(session, kind="drop_question", subject={"fact_id": 3}, excerpt="a question")
    assert _excerpt_of(session, made) == "a question"


def test_dismissal_label_hides_a_private_notes_words(session):
    entry = _note(session, is_private=True, content=SECRET)
    payload = {"kind": "dismiss_suggestion", "subject": {"entry_id": entry.id}, "from": SECRET, "excerpt": SECRET}
    label = routes_inbox._dismissal_label(session, "dismiss_suggestion", payload)
    assert "Zanzibarsecret" not in label


def test_dismissal_label_still_quotes_a_public_excerpt(session):
    payload = {"kind": "dismiss_insight", "subject": {"key": "k"}, "excerpt": "tee times"}
    assert routes_inbox._dismissal_label(session, "dismiss_insight", payload) == "tee times"


# L-general-667: the scrub migration's edges.

def _run_migration(session):
    spec = importlib.util.spec_from_file_location("scrub_mig_l667", MIG)
    mig = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mig)
    with Operations.context(MigrationContext.configure(session.connection())):
        mig.upgrade()
    session.expire_all()


def _row(session, entry_id, payload):
    session.add(AuditLog(action="correction", entity_type="entry", entity_id=entry_id, detail="x", payload=payload, actor="user"))
    session.flush()


def _payloads(session):
    return [p if isinstance(p, dict) else json.loads(p) for p in session.execute(text("SELECT payload FROM audit_log ORDER BY id")).scalars()]


def test_migration_with_no_rows_is_a_no_op(session):
    _run_migration(session)
    assert _payloads(session) == []


def test_migration_twice_is_the_same_as_once(session):
    entry = _note(session, is_private=True)
    _row(session, entry.id, {"kind": "refile", "excerpt": SECRET, "to": "Money"})
    _run_migration(session)
    once = _payloads(session)
    _run_migration(session)
    assert _payloads(session) == once == [{"kind": "refile", "to": "Money"}]


def test_migration_leaves_public_rows_and_other_keys_alone(session):
    private = _note(session, is_private=True)
    public = _note(session)
    _row(session, public.id, {"kind": "refile", "excerpt": "tee times"})
    _row(session, private.id, {"kind": "refile", "from": "A", "to": "B", "excerpt": SECRET})
    _row(session, private.id, {"kind": "refile"})
    _run_migration(session)
    got = _payloads(session)
    assert got[0] == {"kind": "refile", "excerpt": "tee times"}
    assert got[1] == {"kind": "refile", "from": "A", "to": "B"}
    assert got[2] == {"kind": "refile"}


def test_migration_skips_malformed_json_and_scrubs_the_rest(session):
    entry = _note(session, is_private=True)
    _row(session, entry.id, {"kind": "refile", "excerpt": SECRET})
    session.execute(text("INSERT INTO audit_log (action, entity_type, entity_id, detail, payload, actor, created_at) "
                         "VALUES ('correction', 'entry', :i, 'x', :p, 'user', CURRENT_TIMESTAMP)"),
                    {"i": entry.id, "p": '{"excerpt": "broken'})
    _run_migration(session)
    raw = session.execute(text("SELECT payload FROM audit_log ORDER BY id")).scalars().all()
    assert "Zanzibarsecret" not in raw[0]
    assert raw[1] == '{"excerpt": "broken'


def test_migration_scrubs_only_while_the_note_is_private(session):
    entry = _note(session, is_private=True)
    _row(session, entry.id, {"kind": "refile", "excerpt": SECRET})
    entry.is_private = False  # made public again before the migration ran
    session.flush()
    _run_migration(session)
    assert _payloads(session)[0].get("excerpt") == SECRET


def test_migration_ignores_rows_about_other_entity_types(session):
    entry = _note(session, is_private=True)
    session.add(AuditLog(action="x", entity_type="document", entity_id=entry.id, detail="x", payload={"excerpt": "kept"}, actor="user"))
    session.flush()
    _run_migration(session)
    assert _payloads(session)[0] == {"excerpt": "kept"}


def test_migration_without_the_tables_returns(session):
    spec = importlib.util.spec_from_file_location("scrub_mig_l667b", MIG)
    mig = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mig)
    session.execute(text("DROP TABLE audit_log"))
    with Operations.context(MigrationContext.configure(session.connection())):
        mig.upgrade()
