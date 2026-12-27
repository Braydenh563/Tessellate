"""L-chat-1113: the Activity panel's Agent runs are kept on the server (`activity_runs`), so a
reload lists the runs that ended before it instead of none (agent-activity.js `restoreAgentRuns`; the live
reload is in tests/test_activity_runs_860.py)."""

from __future__ import annotations

from tessellate.api import routes_activity_runs


def _run(name="Summarise my week", ended=100.0, **extra):
    return {"kind": "plan", "name": name, "icon": "ph:compass", "state": "done", "started": ended - 5, "ended": ended,
            "steps": [{"text": "Find the notes", "state": "done", "tools": ["Searched notes"]}], **extra}


def test_an_ended_run_comes_back_after_a_reload(client):
    kept = client.put("/activity/runs/run-a1", json=_run())
    assert kept.status_code == 200
    runs = client.get("/activity/runs").json()["runs"]
    assert [run["id"] for run in runs] == ["run-a1"]
    assert runs[0]["name"] == "Summarise my week"
    assert runs[0]["steps"][0]["tools"] == ["Searched notes"]


def test_runs_list_oldest_first_and_prune_to_the_newest(client, monkeypatch):
    monkeypatch.setattr(routes_activity_runs, "KEEP_ROWS", 3)
    for index in range(5):
        client.put(f"/activity/runs/run-{index}", json=_run(name=f"Run {index}", ended=100.0 + index))
    assert [run["id"] for run in client.get("/activity/runs").json()["runs"]] == ["run-2", "run-3", "run-4"]


def test_remove_takes_one_run_out(client):
    client.put("/activity/runs/run-x", json=_run())
    client.put("/activity/runs/run-y", json=_run(ended=200.0, state="failed"))
    removed = client.delete("/activity/runs/run-x")
    assert removed.status_code == 200
    assert [run["id"] for run in client.get("/activity/runs").json()["runs"]] == ["run-y"]


def test_a_running_state_or_strange_id_is_refused(client):
    running = client.put("/activity/runs/run-z", json=_run(state="running"))
    strange = client.put("/activity/runs/run%20z", json=_run())
    assert (running.status_code, strange.status_code) == (422, 422)


def test_only_the_kept_runs_that_fit_are_put_back():
    """Fifty runs are kept and twelve are listed: putting all fifty back pushed the first row out from under
    `insertBefore`, which threw and left the rest out (seen in a page's console, 2026-12-22)."""
    from tests._app_js import frontend_text

    source = frontend_text("agent-activity.js")
    body = source[source.index("async function restoreAgentRuns(") :][:1200]
    assert "unseen.length - Math.max(0, AGENT_RUN_LIMIT - agentRuns.length)" in body


def test_a_run_waiting_for_an_answer_is_kept(client):
    """A skill that paused on a question ends "paused": the PUT was refused (422) and the run vanished on reload."""
    kept = client.put("/activity/runs/run-p", json=_run(state="paused"))
    assert kept.status_code == 200
