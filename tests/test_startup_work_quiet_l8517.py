"""L-general-8517: the start's own housekeeping is not in the running list the person reads, and a step of it that
fails is seen: the real function, read back through the real routes."""

from __future__ import annotations

from tessellate.api import app as appmod


def test_startup_housekeeping_is_not_in_the_running_list(client, monkeypatch):
    seen = {}

    def peek():
        seen["tasks"] = [t["label"] for t in client.get("/tasks").json()["tasks"]]
        seen["activity"] = [r["label"] for r in client.get("/activity").json()["jobs"]]

    monkeypatch.setattr(appmod, "_check_notebook_file", peek)
    appmod._startup_maintenance()
    assert seen and "Housekeeping" not in seen["tasks"] + seen["activity"], seen
    assert "maintenance" not in [h["kind"] for h in client.get("/tasks").json()["history"]]
    assert "maintenance" not in [r["kind"] for r in client.get("/activity").json()["finished"]]


def test_a_startup_step_that_fails_is_listed(client, monkeypatch):
    def boom():
        raise RuntimeError("no")

    monkeypatch.setattr(appmod, "_check_data_folder", boom)
    appmod._startup_maintenance()
    for rows in (client.get("/tasks").json()["history"], client.get("/activity").json()["finished"]):
        said = [r for r in rows if r["kind"] == "maintenance"]
        assert [r["outcome"] for r in said] == ["failed"] and "check the data folder" in said[0]["detail"], rows
