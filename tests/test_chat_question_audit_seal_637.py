"""A chat question in the audit log is sealed with the vault key (L-general-637).

Owner decision 2026-12-20: `audit_log.detail` of a `queried` (and the `forgot`
that names it) holds the typed question only sealed. The Ask again chips and the
Activity "Asked" line read it while unlocked; locked, Activity shows
'question hidden' and no chip is offered; the audit CSV never carries the words.
With no vault the question is kept as before (hub decision 2026-12-20).
"""

from __future__ import annotations

import json

import pytest
from sqlalchemy import text

from tessellate.core import crypto, vault
from tessellate.core.database_models_more import AuditLog

CANARY = "What did Dr Hollowell say about ZEBRAQUARTZ3?"
HIDDEN = "question hidden"


def _stream(client, question, **body):
    with client.stream("POST", "/chat/stream", json={"question": question, "notes_only": True, **body}) as r:
        for line in r.iter_lines():
            if line.strip():
                json.loads(line)


def _raw_details(session) -> list[str]:
    session.expire_all()
    return [row[0] or "" for row in session.execute(text("SELECT detail FROM audit_log WHERE action = 'queried'")).all()]


def _asked(client) -> list[str]:
    items = client.get("/library").json()
    items = items.get("items", items) if isinstance(items, dict) else items
    return [i["preview"] for i in items if i.get("kind") == "activity" and i["title"].startswith("Asked")]


@pytest.fixture
def open_vault(session):
    vault.close()
    vault.create(session, "test-passphrase")
    session.commit()
    yield
    vault.close()


def test_the_question_is_sealed_at_rest_and_readable_unlocked(ai_client, fake_ollama, session, open_vault):
    fake_ollama.librarian_reply = "Nothing found."
    _stream(ai_client, CANARY)

    raw = _raw_details(session)
    assert raw and all("ZEBRAQUARTZ3" not in d for d in raw)
    assert any(crypto.is_encrypted(d) for d in raw)
    assert CANARY in ai_client.get("/chat/recent").json()
    assert CANARY in _asked(ai_client)


def test_the_audit_export_never_carries_the_question(ai_client, fake_ollama, session, open_vault):
    fake_ollama.librarian_reply = "Nothing found."
    _stream(ai_client, CANARY)

    csv_text = ai_client.get("/audit/export.csv").text
    assert "ZEBRAQUARTZ3" not in csv_text
    assert "queried" in csv_text


def test_locked_shows_question_hidden_and_offers_no_chip(ai_client, fake_ollama, session, open_vault):
    fake_ollama.librarian_reply = "Nothing found."
    _stream(ai_client, CANARY)
    vault.close()

    assert HIDDEN in _asked(ai_client)
    assert not any("ZEBRAQUARTZ3" in p for p in _asked(ai_client))
    assert ai_client.get("/chat/recent").json() == []


def test_forgetting_a_chip_is_sealed_too(ai_client, fake_ollama, session, open_vault):
    fake_ollama.librarian_reply = "Nothing found."
    _stream(ai_client, CANARY)
    ai_client.delete("/chat/recent", params={"question": CANARY})

    session.expire_all()
    dump = "\n".join(str(r[0]) for r in session.execute(text("SELECT detail FROM audit_log")).all())
    assert "ZEBRAQUARTZ3" not in dump
    assert CANARY not in ai_client.get("/chat/recent").json()


def test_with_no_vault_the_question_is_kept_as_before(ai_client, fake_ollama, session):
    """Changed by the hub's decision of 2026-12-20 (intent moved): with no vault
    there is no key and the notes are plain too, so storing 'question hidden'
    only emptied Ask again for every install without one."""
    vault.close()
    fake_ollama.librarian_reply = "Nothing found."
    _stream(ai_client, CANARY)

    assert _raw_details(session) == [CANARY]
    assert session.query(AuditLog).filter_by(action="queried").one().detail == CANARY
    offered = ai_client.get("/chat/recent").json()
    assert offered == [CANARY]
