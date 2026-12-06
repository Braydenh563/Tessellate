"""The code editor audit of 2026-12-06 (L-documents-147 to 169), one test per row."""

from __future__ import annotations

from tessellate.core import activity, jobruns


def test_a_leased_run_whose_tab_went_away_leaves_the_running_list():
    """L-documents-147: `_prune` dropped the job but left its ledger run live,
    so /tasks listed the run as running for ever."""
    activity.clear()
    job = activity.start("code-run", "Running page.html", stoppable=True, lease=12.0)
    assert jobruns.live_kinds() == {"code-run"}
    job.beat -= 13.0
    assert activity.snapshot() == []
    assert jobruns.live_kinds() == set()
    assert job.run.ended
    activity.clear()
