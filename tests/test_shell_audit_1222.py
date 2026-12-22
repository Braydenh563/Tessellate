"""The shell faults the second audit of 2026-12-22 found."""

from __future__ import annotations

from tests._app_js import JS_DIR


def _runs(client) -> dict:
    return {run["kind"]: run for run in client.get("/jobs/last-runs").json()["jobs"]}


def test_select_all_fires_a_change_the_grid_hears() -> None:
    """The All view's cards are wired on the grid, so the tick's event must bubble."""
    source = (JS_DIR / "library-selectbars.js").read_text(encoding="utf-8")
    handler = source[source.index('closest?.("button[data-select-all-for]")') :]
    handler = handler[: handler.index("\n});")]
    assert 'new Event("change", { bubbles: true })' in handler


def test_a_restored_backup_leaves_no_job_running(client) -> None:
    """The snapshot is taken while its own job row says running."""
    name = client.post("/backups").json()["name"]
    restored = client.post("/backups/restore", json={"name": name})
    assert restored.status_code == 200
    row = _runs(client)["backup"]
    assert row["status"] == "ok", row


def test_the_markdown_preview_names_the_files_it_leaves_out() -> None:
    data = (JS_DIR / "settings-data.js").read_text(encoding="utf-8")
    assert "markdownPreview(chosen, status, skipped)" in data
    sheet = (JS_DIR / "app-import.js").read_text(encoding="utf-8")
    assert '"is not Markdown"' in sheet and "left.textContent = skipped;" in sheet
