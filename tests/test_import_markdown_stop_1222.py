"""Source text: the status line is a piece of a browser script, so it is cut out and run in node; the rest is behaviour.

Importing a large .zip says how far it is and can be stopped (L-general-3193).

One request reads the whole file, a thousand notes in fifteen seconds, and there was no row in Activity to watch or
to stop, unlike the import from another app. What came in before Stop stays, joined up, and the same file again
brings the rest.
"""

from __future__ import annotations

import io
import json
import shutil
import subprocess
import textwrap
import zipfile
from pathlib import Path

import pytest

from tessellate.api import routes_settings_transfer as transfer
from tessellate.core import activity

ROOT = Path(__file__).resolve().parent.parent


def _zip(count: int) -> bytes:
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as archive:
        for n in range(count):
            link = " See [[Note 0]]." if n else ""
            archive.writestr(f"Note {n}.md", f"The thought numbered {n}.{link}")
    return out.getvalue()


def _send(client, data: bytes, **form):
    return client.post("/import/markdown", files=[("files", ("vault.zip", data, "application/zip"))], data=form)


def _row() -> dict | None:
    return next((row for row in activity.snapshot() if row["kind"] == "import"), None)


@pytest.fixture()
def watched(monkeypatch):
    """The Activity row as it stood when each note was written; `at` presses Stop on that note."""
    seen: list[dict] = []
    press: dict[str, int] = {}
    write = transfer._note_from_vault_file

    def watching(session, meta, body, relative, folder=""):
        entry = write(session, meta, body, relative, folder)
        row = _row()
        assert row is not None, "nothing in Activity to watch or stop"
        seen.append(row)
        if len(seen) == press.get("at"):
            assert activity.stop(row["id"])[0]
        return entry

    monkeypatch.setattr(transfer, "_note_from_vault_file", watching)
    return seen, press


def test_a_zip_counts_its_notes_as_they_come_in(client, watched):
    seen, _ = watched
    got = _send(client, _zip(12)).json()
    assert got["imported"] == 12 and got["stopped"] is False
    assert all(row["stoppable"] for row in seen)
    assert seen[0]["detail"] == "0 of 12 notes" and seen[-1]["detail"] == "11 of 12 notes"
    assert seen[6]["progress"] == pytest.approx(0.5)
    assert _row() is None  # and the row is gone when it is done


def test_the_count_leaves_out_what_was_unticked(client, watched):
    seen, _ = watched
    assert _send(client, _zip(5), exclude=json.dumps(["vault.zip//Note 4.md"])).json()["imported"] == 4
    assert seen[-1]["detail"] == "3 of 4 notes"


def test_stop_keeps_what_came_in_and_the_same_file_brings_the_rest(client, watched):
    _, press = watched
    press["at"] = 4
    data = _zip(10)
    got = _send(client, data)
    assert got.status_code == 201
    body = got.json()
    assert body["stopped"] is True and body["imported"] == 4 and len(body["ids"]) == 4
    assert len(client.get("/entries").json()) == 4
    # Joined up, as a whole import is.
    assert client.get(f"/entries/{body['ids'][1]}/links").json()
    press.clear()
    rest = _send(client, data).json()
    assert rest["imported"] == 6 and rest["already"] == 4 and rest["stopped"] is False


def test_a_stopped_import_is_recorded_as_stopped(client, watched):
    _, press = watched
    press["at"] = 2
    _send(client, _zip(5))
    run = next(row for row in client.get("/activity/history").json()["runs"] if row["kind"] == "import")
    assert run["outcome"] == "cancelled" or "stopped" in json.dumps(run).lower()


NODE = shutil.which("node")


def _js(name: str) -> str:
    return (ROOT / "frontend" / "js" / name).read_text(encoding="utf-8")


@pytest.mark.skipif(NODE is None, reason="needs node")
def test_the_status_line_shows_the_count_and_a_stop_that_goes_with_the_import():
    source = _js("app-import.js")
    at = source.index("  function watchImport(")
    piece = source[at : source.index("\n  }\n", at) + 5]
    script = textwrap.dedent("""
        const ticks = [];
        globalThis.setTimeout = (fn) => ticks.push(fn);
        const jobs = [{ id: "other", kind: "ocr", stoppable: true, detail: "1 of 2" },
                      { id: "j7", kind: "import", stoppable: true, detail: "300 of 1000 notes" }];
        const apiJson = async () => ({ jobs });
        const stopped = [];
        const ensureModule = async () => true;
        const ActivityKit = { stopJob: async (id) => stopped.push(id) };
        const setLabel = (el, text) => { el.text = text; el.kids = []; };
        const smallButton = (label, title, run) => ({ label, title, run, disabled: false });
        globalThis.document = { createElement: () => ({ setAttribute() {}, textContent: "" }) };
        const status = { text: "", kids: [], firstChild: { isConnected: true }, append(...more) { this.kids.push(...more); } };
        __PIECE__
        (async () => {
          const out = {};
          const watch = watchImport(status, "Importing 1 file");
          out.start = status.text;
          await ticks.shift()();
          out.during = status.kids.map((kid) => kid.textContent || "").join("");
          const stop = status.kids.find((kid) => kid && kid.run);
          out.label = stop.label;
          const stopKid = stop;
          await stop.run();
          await ticks.shift()();
          out.same = status.kids.filter((kid) => kid.run).length === 1 && status.kids.includes(stopKid);
          out.stopped = stopped;
          out.disabled = stop.disabled;
          status.firstChild.isConnected = false;  // the line says something else now
          await ticks.shift()();
          out.left = ticks.length;
          out.pressed = watch.stopped;
          console.log(JSON.stringify(out));
        })();
    """).replace("__PIECE__", piece)
    out = json.loads(subprocess.run([NODE, "-e", script], capture_output=True, text=True, check=True, timeout=30).stdout)
    assert out["start"].endswith("Importing 1 file…")
    assert "300 of 1000 notes" in out["during"]
    assert "Stop" in out["label"] and out["stopped"] == ["j7"] and out["disabled"] is True
    assert out["same"] is True  # painted in place: Stop keeps the focus
    assert out["left"] == 0 and out["pressed"] is True


def test_both_imports_use_the_one_line_and_a_stop_ends_the_batches_after_it():
    markdown = _js("settings-data.js").split("async function importMarkdown", 1)[1].split("\n  }\n", 1)[0]
    assert "watchImport(" in markdown and "part.stopped" in markdown
    assert "watchImport(" in _js("app-import.js").split("async function importFromApp", 1)[1]
