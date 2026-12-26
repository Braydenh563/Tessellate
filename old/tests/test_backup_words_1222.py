"""Source text: the words are built in the page, so the functions run in node: what the page says of a backup's files and of its last run (L-general-4645, 4647)."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

JS = Path(__file__).resolve().parents[1] / "frontend" / "js"


def _kit(call: str):
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    script = (
        "const window = {}; const parseServerTime = (s) => new Date(s);\n"
        "const nounCount = (n, one, many = `${one}s`) => `${n} ${n === 1 ? one : many}`;\n"
        + (JS / "settings-backups.js").read_text(encoding="utf-8")
        + f"\nprocess.stdout.write(JSON.stringify(window.BackupsKit.{call} ?? null));"
    )
    done = subprocess.run([node, "-e", script], capture_output=True, text=True, timeout=30)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


def test_a_row_says_what_it_holds_and_what_it_does_not():
    assert _kit("holds({files: 3, files_bytes: 2048})") == "3 pictures and files, 2.0 KB"
    assert _kit("holds({files: 0, files_bytes: 0})") == "no pictures or files to keep"
    assert _kit("holds({files: null})") == "notes and documents only, no pictures or files"


def test_the_restore_question_names_the_files_and_the_lost_ones():
    counts = "backup: {notes: 2, documents: 1}, live: {notes: 5, documents: 1}"
    said = _kit(f"question({{{counts}, files: {{held: 4, lost: 0}}}})")
    assert "2 notes and 1 document; the notebook has 5 and 1 now" in said
    assert "4 pictures and files come back with it" in said and "cannot be found" not in said
    old = _kit(f"question({{{counts}, files: {{held: null, lost: 2}}}})")
    assert "before backups held pictures and files" in old and "2 pictures and files it names cannot be found" in old
    whole = _kit(f"question({{{counts}, files: {{held: null, lost: 0}}}})")
    assert "all still here" in whole
    assert "backed up first" in _kit("question({})")


def test_the_answer_says_how_many_came_back():
    assert _kit("restored({files: 1, missing: 0})") == "Backup restored with 1 picture or file put back. Unlock it to carry on."
    assert "2 pictures and files could not be found." in _kit("restored({files: 0, missing: 2})")


@pytest.mark.parametrize(
    ("run", "copy", "said"),
    [
        (None, "2026-11-14T08:00:00Z", "2026-11-14T08:00:00Z"),  # the restored notebook never ran one
        ({"ran": True, "status": "ok", "finished_at": "2026-11-10T08:00:00Z"}, "2026-11-14T08:00:00Z", "2026-11-14T08:00:00Z"),
        ({"ran": True, "status": "failed", "finished_at": "2026-11-15T08:00:00Z"}, "2026-11-14T08:00:00Z", "2026-11-15T08:00:00Z"),
    ],
)
def test_after_a_restore_the_last_backup_is_the_one_in_the_list(run, copy, said):
    got = _kit(f"lastRun({json.dumps(run)}, [{{origin: 'restore', created_at: '2026-11-16T00:00:00Z'}}, {{origin: 'daily', created_at: '{copy}'}}])")
    assert got["ran"] and got["finished_at"] == said


def test_with_no_copy_the_jobs_own_record_stands():
    assert _kit("lastRun(null, [{origin: 'restore', created_at: '2026-11-16T00:00:00Z'}])") is None


@pytest.mark.parametrize(("why", "asked"), [("bin", "/contacts/7"), ("gone", "/contacts/7?unmade=true")])
def test_undo_of_bringing_back_a_binned_contact_returns_it_to_the_bin(why, asked):
    """Only one that was gone altogether is removed for good; `unmade` on a binned one would lose it and its log."""
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    script = (
        "const window = {}; const SPACE_ALL = 'all'; const said = [];\n"
        "const apiJson = async (path, init) => said.push(`${init.method} ${path}`);\n"
        + (JS / "settings-backups.js").read_text(encoding="utf-8")
        + f"\nwindow.BackupsKit.takeOut({{kind: 'contact', id: 7, why: '{why}', files: []}}).then(() => process.stdout.write(JSON.stringify(said)));"
    )
    done = subprocess.run([node, "-e", script], capture_output=True, text=True, timeout=30)
    assert done.returncode == 0, done.stderr
    assert json.loads(done.stdout) == [f"DELETE {asked}"]
