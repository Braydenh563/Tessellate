"""A start-up step whose work fails is recorded as not finished, never as done (L-general-11701)."""

from __future__ import annotations

import pytest

from tessellate.api import app as app_module
from tessellate.core import events, jobruns
from tessellate.entry import manager_purge


def _broken(*_args, **_kwargs):
    raise OSError(28, "No space left on device")


@pytest.mark.parametrize("module, work, step", [
    (manager_purge, "purge_expired_deleted", "clear expired notes from the bin"),
    (manager_purge, "clear_dangling_filing_similar", "clear expired notes from the bin"),
    (events, "compact", "tidy the edit history"),
])
def test_work_that_fails_inside_a_step_is_recorded(client, monkeypatch, module, work, step):
    monkeypatch.setattr(module, work, _broken)
    app_module._startup_maintenance()
    run = next(r for r in jobruns.history() if r["kind"] == "maintenance")
    assert (run.get("outcome") or run.get("status")) == "failed" and step in str(run), run
