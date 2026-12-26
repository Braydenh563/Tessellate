"""The run history and the Ask history hold no private words in the clear (L-general-3094).

Each was read off the disk before: an Ask answer's citations and match words beside a sealed question, an agent run's
steps beside its sealed name, and a private recording's title in the History tab's table.
"""

from __future__ import annotations

import json
import threading

from sqlalchemy import text

from tessellate.api import routes_studio
from tessellate.core import crypto, database, deps, event_words, jobrun_log, jobruns, question_seal, vault
from tessellate.core.database import ActivityRun, AskTurn, JobRunLog, Recording
from tests.test_private_sealed_columns import PASSWORD, _note, _on_disk, signed_in  # noqa: F401

STEPS = [{"text": "Looked for Ashcombe", "state": "done", "tools": ["search Bracknell"]}]
AGENT = {"kind": "agent", "name": "Ashcombe", "detail": "Found Bracknell", "steps": STEPS}


def _here(session, *tables: str) -> list[str]:
    return [found for found in _on_disk(session) if found.split(".")[0] in tables]


def _private_space(client) -> str:
    made = client.post("/spaces", json={"name": "Quiet", "is_private": True})
    assert made.status_code in (200, 201), made.text
    space = made.json()["id"]
    opened = client.post("/private-spaces/unlock", json={"secret": PASSWORD})
    assert opened.status_code == 200, opened.text
    return space


def _ask(client, question: str, space: str = "default") -> None:
    asked = client.post("/chat/stream", json={"question": question, "notes_only": True}, headers={"X-Workspace-ID": space})
    assert asked.status_code == 200, asked.text


def test_an_ask_in_a_private_space_leaves_nothing_readable(client, session):
    space = _private_space(client)
    _note(client, "Quillfeather lives by the Larkspur gate since March 2024.", space=space)
    _ask(client, "when did Quillfeather move to the Larkspur gate in March", space)
    assert _here(session, "ask_turns", "job_run_log") == []


def test_a_private_space_s_kept_answer_is_sealed_with_its_citations(client, session):
    space = _private_space(client)
    cited = json.dumps([{"note_id": 1, "sentence": "Quillfeather lives here."}])
    session.add(AskTurn(question="q", answer="Quillfeather", grounding=cited, match_info=json.dumps({"1": "Larkspur"}), workspace_id=space))
    session.commit()
    assert _here(session, "ask_turns") == []
    with database.impersonate_workspace(session, space):
        assert session.query(AskTurn).one().grounding == cited


def test_a_question_s_own_words_are_sealed_in_any_space(client, session):
    _note(client, "Quillfeather lives by the Larkspur gate since March 2024.")
    _ask(client, "when did Quillfeather move to the Larkspur gate in March")
    phrase, lines = session.execute(text("SELECT when_phrase, (SELECT lines FROM job_run_log WHERE kind = 'generation') FROM ask_turns")).one()
    assert crypto.is_encrypted(phrase) and crypto.is_encrypted(lines)
    assert session.query(AskTurn).one().when_phrase == "in March"
    kept = jobrun_log.stored(5, deps.get_db(), set())
    assert kept[0]["lines"] and kept[0]["lines"][0]["text"]


def test_an_agent_run_keeps_its_steps_sealed_and_reads_them_back(client, session):
    reply = client.put("/activity/runs/abc", json=AGENT)
    assert reply.status_code == 200
    assert _here(session, "activity_runs") == []
    run = client.get("/activity/runs").json()["runs"][0]
    assert (run["name"], run["detail"], run["steps"]) == ("Ashcombe", "Found Bracknell", STEPS)


def test_locked_an_agent_run_reads_as_hidden(client, session):
    client.put("/activity/runs/abc", json=AGENT)
    vault.close()
    session.expire_all()
    with vault.acting_for("nobody"):
        run = session.query(ActivityRun).one()
        assert (run.name, run.detail, run.steps) == (question_seal.TURN_HIDDEN, "", None)


def _sign_in_sweep_is_over() -> None:
    """The sign-in grants the key, and the grant seals older rows on a thread: rows added while it runs are sealed by it."""
    for running in [t for t in threading.enumerate() if t.name == "seal-private-files"]:
        running.join(30)
        assert not running.is_alive(), "the sign-in's sweep did not finish"


def test_older_plain_rows_are_sealed_by_the_sweep(client, session):
    _sign_in_sweep_is_over()
    session.add(AskTurn(question="q", answer="a", when_phrase="Ashcombe", match_info=json.dumps({"1": "Bracknell"})))
    session.add(ActivityRun(run_id="old", kind="agent", name="Ashcombe", detail="Bracknell", steps=STEPS))
    session.add(ActivityRun(run_id="job", kind="job", name="Backup", detail="Saved", steps=[]))
    session.commit()
    assert _here(session, "ask_turns", "activity_runs")
    question_seal.seal_legacy(deps.get_db())
    assert _here(session, "ask_turns", "activity_runs") == []
    session.expire_all()
    assert session.get(ActivityRun, "old").steps == STEPS and session.query(AskTurn).one().when_phrase == "Ashcombe"
    assert session.execute(text("SELECT name, detail FROM activity_runs WHERE run_id = 'job'")).one() == ("Backup", "Saved")


def test_a_run_names_no_private_recording(client, session):
    space = _private_space(client)
    session.add_all([Recording(title="Quillfeather", workspace_id=space), Recording(title="Standup", workspace_id="default")])
    session.commit()
    ids = dict(session.execute(text("SELECT workspace_id, id FROM recordings")).all())
    assert event_words.run_name(session, "recording", ids[space], "Quillfeather") == "a private recording"
    assert event_words.run_name(session, "recording", ids["default"], "Standup") == "“Standup”"


def test_a_private_space_s_overview_and_code_run_are_not_named(client, session, monkeypatch):
    space = _private_space(client)
    monkeypatch.setattr(routes_studio.natural_voice, "available", lambda: True)
    monkeypatch.setattr(routes_studio.studio, "script", lambda *a, **k: ["one"])
    monkeypatch.setattr(routes_studio.jobs, "thread", lambda *a, **k: None)
    inside = {"X-Workspace-ID": space}
    for path, body in (("/studio/overview", {"topic": "Larkspur"}), ("/documents/run-jobs", {"label": "Running Larkspur.js"})):
        reply = client.post(path, json=body, headers=inside)
        assert reply.status_code < 300
    titles = [run["title"] for run in jobruns.live()]
    assert "Making an overview" in titles and "Running a private document" in titles
    assert "Larkspur" not in str(titles)


def test_the_one_pass_takes_the_name_out_of_an_older_run(client, session):
    from datetime import datetime

    from tessellate.entry import private_once

    for kind, title in (("transcription", "Transcribing “Quillfeather”"), ("backup", "Backed up")):
        session.add(JobRunLog(run_id=kind, kind=kind, title=title, label=title, logged_at=datetime(2026, 12, 20)))
    session.commit()
    session.execute(text("DELETE FROM audit_log WHERE entity_type = :mark"), {"mark": private_once.MARK[1]})
    session.commit()
    private_once.run(session)
    assert _here(session, "job_run_log") == []
    assert session.execute(text("SELECT title FROM job_run_log WHERE run_id = 'backup'")).scalar() == "Backed up"


