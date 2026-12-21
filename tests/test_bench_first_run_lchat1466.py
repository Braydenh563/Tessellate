"""Source text: the bench box is page JS (needs a browser to draw); the server half is asserted on real state. L-chat-1466: with no bench report the bench box says so and what the test does, and says when it cannot start.

The first-run suggestion needs a finished report; a fresh notebook has none, so the box names the
next step instead of staying blank. Fake transport; no model runs.
"""

from __future__ import annotations

from pathlib import Path

from tessellate.entry import manager

ROOT = Path(__file__).resolve().parent.parent


def test_the_state_says_why_the_bench_cannot_start_on_a_fresh_notebook(client, session):
    manager.create_entry(session, "# Golf\n\nNine holes with Sam on Saturday, a good round.")
    got = client.get("/models/bench").json()
    assert "at least" in got["short"] and "filed notes" in got["short"]


def test_the_state_has_no_reason_when_the_notebook_has_enough(client, session, monkeypatch):
    from tessellate.ai import bench

    monkeypatch.setattr(bench, "too_few", lambda s: None)
    assert client.get("/models/bench").json()["short"] is None


def test_the_status_line_without_a_report_names_the_next_step():
    """Source text: the status line is page JS that needs a browser, and the empty-report branch cannot be reached without a real run."""
    js = (ROOT / "frontend" / "js" / "model-bench.js").read_text(encoding="utf-8")
    body = js.split("function benchStatusLine(", 1)[1].split("\n  }\n", 1)[0]
    assert "Not tested yet" in body and "state.short" in body
