"""Ledger L-general-637: a chat question is not copied into the log viewer or the run ledger.

The question stays where the app uses it: the audit row feeds Ask again and the Activity "Asked" line. It used to be
copied as well into the in-app log buffer (`GET /logs`) and the run ledger's title and label (`job_run_log`), where it
reached backups and a screen share of Settings, Logs. Those two now say how long the question was, not what it said.
"""

from __future__ import annotations

import json

import pytest

from tessellate.core.database_models_more import AuditLog
from tessellate.core.database import JobRunLog
from tessellate.entry import manager

CANARY = "What did Dr Hollowell say about ZEBRAQUARTZ3?"


@pytest.fixture()
def beans(session):
    manager.create_entry(session, "The beans need netting next week")
    session.commit()
    return session


def _stream(client, **body):
    with client.stream("POST", "/chat/stream", json={"question": CANARY, **body}) as r:
        for line in r.iter_lines():
            if line.strip():
                json.loads(line)


@pytest.mark.parametrize("body", [{"use_tools": False}, {"use_tools": True}, {"notes_only": True}])
def test_the_log_viewer_and_run_ledger_hold_no_question_words(ai_client, beans, body):
    _stream(ai_client, **body)
    logs = json.dumps(ai_client.get("/logs", params={"limit": 500}).json())
    assert "ZEBRAQUARTZ3" not in logs and "Hollowell" not in logs
    beans.expire_all()
    runs = beans.query(JobRunLog).all()
    assert runs, "the turn opened a run"
    assert all("ZEBRAQUARTZ3" not in f"{r.title} {r.label}" for r in runs)
    assert any(f"{len(CANARY)} characters" in r.title for r in runs)


def test_the_plain_chat_route_logs_no_question_words(ai_client, beans):
    reply = ai_client.post("/chat", json={"question": CANARY})
    assert reply.status_code == 200
    assert "ZEBRAQUARTZ3" not in json.dumps(ai_client.get("/logs", params={"limit": 500}).json())


def test_the_audit_row_keeps_the_question_for_ask_again_and_activity(ai_client, beans):
    _stream(ai_client, use_tools=False)
    beans.expire_all()
    asked = beans.query(AuditLog).filter(AuditLog.action == "queried").all()
    assert [row.detail for row in asked] == [CANARY]
