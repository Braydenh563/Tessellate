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
    handler = handler[: handler.index("\n  });")]  # the click handler itself
    assert 'new Event("change", { bubbles: true })' in handler


def test_a_restored_backup_leaves_no_job_running(client) -> None:
    """The snapshot is taken while its own job row says running."""
    name = client.post("/backups").json()["name"]
    restored = client.post("/backups/restore", json={"name": name})
    assert restored.status_code == 200
    row = _runs(client)["backup"]
    assert row["status"] == "ok", row


def test_the_markdown_preview_names_the_files_it_leaves_out() -> None:
    """Source text: the preview is a dialog only the browser draws; measured there at 1440, 1024 and 390."""
    data = (JS_DIR / "settings-data.js").read_text(encoding="utf-8")
    assert "markdownPreview(chosen, status, zips, inside, skipped)" in data
    sheet = (JS_DIR / "app-import.js").read_text(encoding="utf-8")
    assert '"is not Markdown"' in sheet and "left.textContent = [skipped, named, no]" in sheet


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


def test_a_connector_between_shapes_follows_a_group_move():
    """Audit a2: only cards and stickies were captured with their connectors, so one joining two
    shapes stayed where it was while they moved."""
    stacking = (JS_DIR / "whiteboard-stacking.js").read_text()
    capture = stacking[stacking.index("function wbCaptureBulkMoveOrigin(") : stacking.index("function wbTranslateSelectionChrome(")]
    assert "d: parsed.d, ...linksOf(kind, id)" in capture
    apply = stacking[stacking.index("**Every line after every move") :]
    assert 'if (entry.kind === "sketch") continue;' not in apply[: apply.index("origin.rigidLinks")]
    #: The outline a connector meets is the shape's live one, in a group move too (`_liveD`).
    assert "item._dragLiveD ?? item._liveD" in (JS_DIR / "whiteboard-connectors.js").read_text()
    frames = (JS_DIR / "whiteboard-frames.js").read_text()
    assert "for (const entry of origin.values()) if (entry.linked?.length) wbUpdateLinkedSketches(entry.id, entry.linked);" in frames


def test_group_by_theme_counts_a_shared_word_in_any_of_its_forms():
    """Audit a2: "Deploys take too long" and "Deploy pipeline is slow" both sat in Other. The group
    is named by the shortest form that was written."""
    from tessellate.api.routes_board_affinity import _by_words

    rows = [
        (1, "Deploys take too long on Fridays"),
        (2, "Deploy pipeline is slow"),
        (3, "Budget review slipped"),
        (4, "Budgets need an owner"),
        (5, "Login page errors"),
        (6, "New logins fail"),
        (7, "Standups run over time"),
        (8, "Office plants"),
    ]
    groups = dict(_by_words(rows))
    assert groups["Deploy"] == [1, 2]
    assert groups["Budget"] == [3, 4] and groups["Login"] == [5, 6]


def test_group_by_theme_brings_the_new_frames_into_view():
    """Audit a2: the frames start right of the rightmost sticky, off a 1440px screen, and nothing moved the view."""
    stamps = (JS_DIR / "whiteboard-map-stamps.js").read_text()
    run = stamps[stamps.index("async function wbAffinityRun(") : stamps.index("// --- AI board actions")]
    assert "wbZoomToFit({ bounds: wbAffinityBounds(frames), refit: false })" in run
