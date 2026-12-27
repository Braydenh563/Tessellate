"""L-general-8517: the start's own housekeeping is not in the running list the person reads."""

from __future__ import annotations

from tessellate.api import routes_activity


def _task(name: str) -> dict:
    return {"kind": "job-maintenance", "name": name, "label": "Housekeeping"}


def test_startup_housekeeping_is_not_in_the_running_list(monkeypatch):
    monkeypatch.setattr(routes_activity, "collect", lambda: [_task(routes_activity.STARTUP_HOUSEKEEPING), _task("measure the notebook folder")])
    names = [row["id"] for row in routes_activity.activity_rows()]
    assert "task:job-maintenance:startup maintenance" not in names, names
    assert "task:job-maintenance:measure the notebook folder" in names, names
