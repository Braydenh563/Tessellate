"""The import report as a page (WORLD_CLASS_PLAN 25b, Brief 48 steps 3 and
4): counts, every skipped item named with its reason, reachable from the
Activity panel's finished line; and the import
as a job with progress per hundred notes and a Stop that lands within 2 s
and keeps what was written."""

from __future__ import annotations

import io
import json
import threading
import zipfile

import pytest

from tessellate.entry.dir_import import parse_frontmatter
from tessellate.core import activity, deps
from tessellate.core.database import Entry
from tessellate.entry import app_import, export_folder
from tests.fixtures import notebook500

BAD = {
    "notes/Garden/9001-broken.json": b"{not json",
    "notes/Garden/9002-empty.md": b"---\ncategory: Garden\n---\n",
    "notes/Garden/9003-binary.md": b"\xff\xfe\xfa not text",
    "stray.exe": b"MZ",
}


@pytest.fixture()
def folder_with_bad_files(client, tmp_path):
    """A 20-note folder export with five deliberate faults: four bad files
    and one attachment taken out."""
    session = deps.get_db().session()
    notebook500.build(session, deps.get_config().uploads_dir, count=20)
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        export_folder.export(session, deps.get_config().uploads_dir, archive)
    session.close()
    source = zipfile.ZipFile(io.BytesIO(buffer.getvalue()))
    manifest = json.loads(source.read("index.json"))
    dropped = next(row["attachments"][0] for row in manifest["notes"] if row["attachments"])
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as archive:
        for name in source.namelist():
            if name != dropped:
                archive.writestr(name, source.read(name))
        for name, data in BAD.items():
            archive.writestr(name, data)
    #: Into an empty notebook, so every note is new.
    deps.reset_app_state()
    deps.init_app_state(data_dir=tmp_path / "empty")
    return out.getvalue(), dropped


def test_the_report_names_every_skip_with_its_reason(client, folder_with_bad_files):
    data, dropped = folder_with_bad_files
    reply = client.post("/import/app?source=memorymap", files=[("files", ("notebook.zip", data, "application/zip"))])
    assert reply.status_code == 201, reply.text
    body = reply.json()
    report = client.get(f"/import/reports/{body['report']}").json()
    names = {item["name"]: item["reason"] for item in report["skipped"]}
    assert names == {
        "notes/Garden/9001-broken.json": "the sidecar could not be read",
        "notes/Garden/9002-empty.md": "empty",
        "notes/Garden/9003-binary.md": "not a text file",
        "stray.exe": "not part of a Tessellate folder export",
        dropped: "attachment missing from the folder",
    }
    #: 20 notes and 3 boards read; the three bad notes were never notes.
    assert report["counts"] == {"files": 1, "read": 23, "written": 23, "skipped": 5, "merged": 0, "documents": 5}


def test_the_report_is_reachable_from_the_activity_panel(client, folder_with_bad_files):
    data, _ = folder_with_bad_files
    activity.clear()
    report_id = client.post("/import/app?source=memorymap", files=[("files", ("n.zip", data, "application/zip"))]).json()["report"]
    #: The finished list carries every run that ended (INBOX 805); the
    #: import's is the one with a report, listed once.
    finished = [row for row in client.get("/activity").json()["finished"] if row.get("report")]
    assert [row["report"] for row in finished] == [report_id]
    assert "imported 23 notes" in finished[0]["detail"]
    assert client.get("/import/reports/../../etc").status_code == 404
    assert client.get("/import/reports/20260101-000000000000-nope").status_code == 404


def test_an_imports_run_leads_to_its_report_in_the_bell_and_the_history(client, folder_with_bad_files):
    """L-general-10603: the bell's row reads `about` off `/tasks`; the history keeps it past a restart."""
    data, _ = folder_with_bad_files
    sent = [client.post("/import/app?source=memorymap", files=[("files", ("n.zip", data, "application/zip"))]).json()["report"] for _ in range(2)]
    ended = [run["about"] for run in client.get("/tasks").json()["history"] if run["kind"] == "import"]
    assert ended == [[["report", report]] for report in reversed(sent)], "two alike are two rows, each with its own"
    kept = [run["report"] for run in client.get("/activity/history").json()["runs"] if run["kind"] == "import"]
    assert kept == list(reversed(sent))


def test_a_second_import_reports_the_notes_as_merged(client, folder_with_bad_files):
    data, _ = folder_with_bad_files
    files = [("files", ("n.zip", data, "application/zip"))]
    client.post("/import/app?source=memorymap", files=files)
    again = client.post("/import/app?source=memorymap", files=files).json()
    assert again["counts"]["merged"] == 23 and again["counts"]["written"] == 0


def _vault(count: int) -> list[tuple[str, bytes]]:
    return [(f"Vault/Folder {i % 20}/note {i}.md", f"Note {i} of the big vault.\n".encode()) for i in range(count)]


def test_5000_files_list_report_per_100_and_stop_within_2_seconds(app_state, session):
    files = _vault(5000)
    read = app_import.read("obsidian", files, parse_frontmatter=parse_frontmatter)
    assert len(read.notes) == 5000 and read.skipped == []
    steps: list[int] = []
    asked = threading.Event()
    stop_sent = threading.Event()
    job = activity.start("import", "Importing from Obsidian", stoppable=True)

    def step(done: int, total: int) -> None:
        steps.append(done)
        if done == 300:
            asked.set()
            #: Held until Stop is sent, so "lands promptly" is counted in notes, not seconds.
            stop_sent.wait(120)

    progress = export_folder.Progress(stopped=lambda: job.stopped, step=step)
    out: dict = {}
    worker = threading.Thread(target=lambda: out.update(app_import.write(session, "obsidian", read.notes, progress)))
    worker.start()
    assert asked.wait(120), "the import never reached 300 notes"
    assert activity.stop(job.id)[0]
    stop_sent.set()
    worker.join(120)
    activity.finish(job)
    #: The writer looks at Stop before each note, so it ends at the next one: no
    #: more than the 300 it had reported, and the thread is gone.
    assert not worker.is_alive()
    assert out["imported"] == 300
    assert out["stopped"] is True
    # Counted, not timed (L-general-70): the Stop lands inside the next report's
    # hundred notes, not after the 4,700 still to write.
    assert out["imported"] <= 400, out["imported"]
    assert steps[:3] == [100, 200, 300]
    kept = session.query(Entry).filter(Entry.source_path.like("obsidian:%")).count()
    assert kept == out["imported"] and 300 <= kept < 5000


def test_the_background_jobs_overview_carries_the_last_import_report(client, folder_with_bad_files):
    """Ledger 1406: the overview's import row offers a Report button."""
    data, _ = folder_with_bad_files
    before = {r["kind"]: r for r in client.get("/jobs/last-runs").json()["jobs"]}
    assert "report" not in before["import"]
    body = client.post("/import/app?source=memorymap", files=[("files", ("notebook.zip", data, "application/zip"))]).json()
    after = {r["kind"]: r for r in client.get("/jobs/last-runs").json()["jobs"]}
    assert after["import"]["report"] == body["report"]
