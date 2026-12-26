"""The dashboard's remarks are built after a write, not on the request that follows it (L-general-675).

`remarks_proactive.build` takes 0.2 to 0.8 s and its memo is keyed on `writes_total()`, so the first
dashboard visit after any note write paid for it. Once the dashboard has asked for remarks, a write
now schedules one build when the notebook has been quiet for `WARM_QUIET` seconds, and the next
request is served from the memo."""

from __future__ import annotations

import pytest

from tessellate.api import remarks_proactive, remarks_warm
from tessellate.entry import manager


@pytest.fixture
def builds(monkeypatch):
    calls: list[int] = []
    real = remarks_proactive.build

    def counted(*args, **kwargs):  # noqa: ANN002, ANN003
        calls.append(1)
        return real(*args, **kwargs)

    monkeypatch.setattr(remarks_proactive, "build", counted)
    monkeypatch.setattr(remarks_warm, "WARM_QUIET", 0.05)
    remarks_warm.MEMO.clear()
    return calls


def test_the_request_after_a_write_is_served_from_the_memo(client, session, builds):
    assert client.get("/insights/remarks").status_code == 200  # the dashboard asks once: cold, built here
    assert len(builds) == 1
    manager.create_entry(session, "# Tea\n\nA note written after the dashboard opened.\n")
    session.commit()
    remarks_warm.settle()
    assert len(builds) == 2, "the write scheduled one build in the background"
    assert client.get("/insights/remarks").status_code == 200
    assert len(builds) == 2, "the request after a write did not build"


def test_a_burst_of_writes_is_one_build(client, session, builds):
    client.get("/insights/remarks")
    for i in range(5):
        manager.create_entry(session, f"# Burst {i}\n\nbody\n")
        session.commit()
    remarks_warm.settle()
    assert len(builds) == 2


def test_nothing_is_built_for_a_dashboard_that_was_never_opened(client, session, builds):
    manager.create_entry(session, "# Quiet\n\nbody\n")
    session.commit()
    remarks_warm.settle()
    assert builds == []


def test_the_job_run_log_does_not_retire_the_memo():
    from tessellate.core import database, write_counts
    from tessellate.core.database_models_jobs import JobRun, JobRunLog

    before = remarks_warm.writes_total()
    write_counts._bump_writes({JobRun, JobRunLog})  # noqa: SLF001
    assert remarks_warm.writes_total() == before
    write_counts._bump_writes({database.Entry})  # noqa: SLF001
    assert remarks_warm.writes_total() == before + 1
