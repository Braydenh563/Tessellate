"""The shell faults the second audit of 2026-12-22 found."""

from __future__ import annotations

import re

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
    assert "markdownPreview(chosen, status, zips, inside, skipped)" in data
    sheet = (JS_DIR / "app-import.js").read_text(encoding="utf-8")
    assert '"is not Markdown"' in sheet and "left.textContent = skipped;" in sheet


def test_a_new_document_moves_the_address_off_the_old_one() -> None:
    """A reload after "New document" opened the document left behind, so the new one looked lost."""
    source = (JS_DIR / "documents-templates.js").read_text(encoding="utf-8")
    blank = source[source.index("async function startBlankDocument") : source.index("async function createDocument")]
    assert 'recordTabVisit("documents", "blank"' in blank
    made = source[source.index("async function ensureDocumentExists") :]
    assert 'recordTabVisit("documents", `doc:${doc.id}`, doc.title, { refine: true })' in made


def test_no_template_runs_two_labels_together() -> None:
    """One newline is a soft break, so Read view showed "Date: ... Attendees:" on one line."""
    source = (JS_DIR / "documents-templates.js").read_text(encoding="utf-8")
    together = re.compile(r"(?<!- )\*\*[^*:\\\n]+:\*\*[^\\\n]*\\n\*\*")
    assert not together.findall(source)
