"""The board's notes folder, the notebook folder and `--export` ask about, or
say, what becomes of private notes (review 2026-12-22, L-general-3010)."""

import io
import json
import sys
import os
import re
import shutil
import subprocess
import zipfile
from pathlib import Path

import pytest

from tessellate.core import deps, vault
from tests._app_js import frontend_text

WORDS = "zanzibar"
SVG = '<svg xmlns="http://www.w3.org/2000/svg" width="10" height="10"></svg>'


@pytest.fixture(autouse=True)
def open_vault(session):
    vault.close()
    vault.create(session, "test-passphrase")
    session.commit()
    yield
    vault.close()


@pytest.fixture
def two(client):
    plain = client.post("/entries", json={"content": "plain note"}).json()
    secret = client.post("/entries", json={"content": f"{WORDS} secret"}).json()
    client.post("/links", json={"source_id": plain["id"], "target_id": secret["id"]})
    assert client.post(f"/entries/{secret['id']}/privacy", json={"private": True}).status_code == 200
    return plain["id"], secret["id"]


def _files(response) -> dict:
    assert response.status_code == 200, response.text
    with zipfile.ZipFile(io.BytesIO(response.content)) as archive:
        return {name: archive.read(name).decode("utf-8", "replace") for name in archive.namelist()}


def _board_folder(client, ids, **extra):
    files = {"svg": ("board.svg", SVG.encode(), "image/svg+xml")}
    data = {"name": "b", "ids": ",".join(map(str, ids)), **extra}
    return _files(client.post("/export/board-folder", data=data, files=files))


def test_the_boards_notes_folder_can_leave_private_notes_out(client, two):
    assert WORDS in "".join(_board_folder(client, two).values())
    left = _board_folder(client, two, leave_private="true")
    assert WORDS not in "".join(left.values()) and "plain note" in "".join(left.values())


def test_the_notebook_folder_names_and_marks_a_private_note(client, two):
    files = _files(client.get("/export/folder"))
    assert not [name for name in files if WORDS in name], list(files)
    md = next(text for name, text in files.items() if name.endswith("-private.md"))
    assert "private: true" in md and WORDS in md


def test_the_notebook_folder_can_leave_private_notes_out(client, two):
    files = _files(client.get("/export/folder?leave_private=true"))
    assert WORDS not in "".join(files.values())
    index = json.loads(files["index.json"])
    assert [n["id"] for n in index["notes"]] == [two[0]]
    sidecar = json.loads(files[index["notes"][0]["sidecar"]])
    assert sidecar["links"] == []


def test_the_command_line_says_what_it_could_not_write(client, two, tmp_path, capsys):
    from tessellate.launcher_tools import _export_markdown

    vault.close()
    assert _export_markdown(str(tmp_path / "out.zip")) == 0
    said = capsys.readouterr().out
    assert "1 private note" in said and "--leave-private" in said
    assert _export_markdown(str(tmp_path / "left.zip"), leave_private=True) == 0
    with zipfile.ZipFile(tmp_path / "left.zip") as archive:
        assert len(archive.namelist()) == 1
    assert deps.get_db() is not None


# --- the dialog the three folder and file exports share ----------------------


def _function(source: str, name: str) -> str:
    match = re.search(rf"^async function {name}\(.*?^\}}", source, re.S | re.M)
    assert match, f"{name} is gone"
    return match.group(0)


def run_dialog(call: str, *, count=2, answer=None, unlock=True) -> dict:
    """`call` run against the real script with the app around it stubbed."""
    source = frontend_text("skills.js")
    stubs = f"""
const said = {{ asked: [], calls: [], unlocks: 0, downloads: [] }};
async function apiJson(path) {{ said.calls.push(path); return {{ count: {count} }}; }}
async function confirmDialog(text, options) {{ said.asked.push(text); return {json.dumps(answer)}; }}
async function ensureVaultOpen() {{ said.unlocks += 1; return {json.dumps(unlock)}; }}
async function downloadFromApi(path, name) {{ said.downloads.push([path, name]); }}
function nounCount(n, noun) {{ return `${{n}} ${{noun}}${{n === 1 ? "" : "s"}}`; }}
"""
    script = (
        stubs
        + _function(source, "askPrivateExport")
        + "\n"
        + _function(source, "downloadExport")
        + f"\n{call}.then((out) => {{ said.out = out ?? null; process.stdout.write(JSON.stringify(said)); }});"
    )
    done = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True)
    return json.loads(done.stdout)


needs_node = pytest.mark.skipif(not shutil.which("node"), reason="needs node")


@needs_node
def test_cancelling_the_dialog_writes_nothing():
    said = run_dialog('downloadExport("folder")', answer=None)
    assert said["asked"] and not said["downloads"]


@needs_node
def test_leaving_private_notes_out_reaches_the_folder_export():
    said = run_dialog('downloadExport("folder")', answer={"ok": True, "checked": True})
    assert said["downloads"] == [["/export/folder?leave_private=true", "tessellate-notebook.zip"]]


@needs_node
def test_no_private_notes_asks_nothing():
    said = run_dialog('downloadExport("json")', count=0)
    assert not said["asked"] and said["downloads"][0][1] == "tessellate-export.json"


def test_the_board_and_the_settings_button_go_through_the_dialog():
    """Source text: a board export and the Settings button need the drawn app."""
    board = frontend_text("whiteboard-export.js")
    run = board[board.index("async function wbExportBoardFolder(") :][:2500]
    assert 'form.append("leave_private"' in run
    for name in ("async function wbCopyAsImage(", "async function wbCopyAsSvg(", "const send = async (chosen)"):
        assert "askPrivateExport(" in board[board.index(name) :][:900], name
    assert 'downloadExport("folder")' in frontend_text("settings-controls.js")


# --- a locked vault (item 5) --------------------------------------------------


@needs_node
def test_including_private_notes_unlocks_first():
    said = run_dialog('downloadExport("json")', answer={"ok": True, "checked": False})
    assert said["unlocks"] == 1 and said["downloads"]


@needs_node
def test_a_dismissed_unlock_writes_nothing():
    said = run_dialog('downloadExport("json")', answer={"ok": True, "checked": False}, unlock=False)
    assert said["unlocks"] == 1 and not said["downloads"]


@needs_node
def test_leaving_them_out_needs_no_unlock():
    said = run_dialog('downloadExport("json")', answer={"ok": True, "checked": True}, unlock=False)
    assert said["unlocks"] == 0 and said["downloads"]


@needs_node
def test_the_count_is_asked_for_the_kind_being_written():
    said = run_dialog('downloadExport("csv")', count=0)
    assert said["calls"] == ["/export/private?kind=csv"]


# --- a board's pictures and text files (item 5 of the second review) -----------


def _cards(*, answer, private_on_board=True, scope="whole") -> dict:
    source = frontend_text("skills.js")
    cards = [{"id": 1, "entry_id": 7}, {"id": 2, "entry_id": 8 if private_on_board else 9}]
    script = f"""
const said = {{ asked: 0, left: "not drawn" }};
const wbFmtState = {{}};
const wbState = {{ nodes: {json.dumps(cards)} }};
const allEntries = [{{ id: 7 }}, {{ id: 8, is_private: true }}, {{ id: 9 }}];
const wbSelectedKeys = () => new Set();
const wbMultiKey = (kind, id) => `${{kind}}:${{id}}`;
const apiJson = async () => ({{ count: 1 }});
const nounCount = () => "1 private note";
const ensureVaultOpen = async () => true;
async function confirmDialog() {{ said.asked += 1; return {json.dumps(None if answer is None else {"ok": True, "checked": answer["leave"]})}; }}
{_function(source, "askPrivateExport")}
askPrivateExport({json.dumps(scope)}, () => {{ said.left = [...(wbFmtState.leaveOut ?? [])]; }})
  .then(() => {{ said.after = wbFmtState.leaveOut ?? null; process.stdout.write(JSON.stringify(said)); }});
"""
    done = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True)
    return json.loads(done.stdout)


@needs_node
def test_a_board_with_a_private_card_asks_before_drawing():
    assert _cards(answer=None) == {"asked": 1, "left": "not drawn", "after": None}
    assert _cards(answer={"leave": True}) == {"asked": 1, "left": [8], "after": None}
    assert _cards(answer={"leave": False})["left"] == []


@needs_node
def test_a_board_with_no_private_card_asks_nothing():
    assert _cards(answer=None, private_on_board=False)["asked"] == 0
    assert _cards(answer=None, scope="selection")["asked"] == 0


def test_the_dialog_asks_for_every_format_that_writes_card_titles():
    board = frontend_text("whiteboard-export.js")
    send = board[board.index("const send = async (chosen)") :][:700]
    assert "chosen.map && chosen.drawsCards === false ? chosen.run(where) : askPrivateExport(" in send
    #: draw.io, outline and Mermaid draw no picture but write titles: none is exempt by name.
    assert "drawio" not in send


@needs_node
def test_a_left_out_card_is_not_named_in_a_text_format():
    source = frontend_text("whiteboard-interchange.js")
    #: Indented inside its module, which `_function` does not read.
    card_title = source[source.index("function wbCardTitleForExport(") :]
    card_title = card_title[: card_title.index("\n}\n") + 3]
    script = f"""
const wbFmtState = {{ leaveOut: new Set([8]) }};
const allEntries = [{{ id: 7, content: "Seven" }}, {{ id: 8, content: "Secret plan" }}];
const noteNamePlain = (words) => words;
{card_title}
process.stdout.write(JSON.stringify([7, 8].map((id) => wbCardTitleForExport({{ entry_id: id }}))));
"""
    done = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True)
    assert json.loads(done.stdout) == ["Seven", "Private note"]


def test_a_binned_private_card_keeps_no_copied_name(client, session):
    from tessellate.api import wb_tree
    from tessellate.core.database import Entry

    entry = Entry(content="x", is_private=True, is_deleted=True)
    session.add(entry)
    session.commit()
    assert wb_tree._note_reference_label(session, entry.id, "Secret plan") == "Private note"


def test_the_command_line_export_runs_in_its_own_process(tmp_path):
    """In a test process the AI services are already wired; the launcher's own are not."""
    target = tmp_path / "out.zip"
    env = {**os.environ, "TESSELLATE_DATA_DIR": str(tmp_path / "data"), "MEMORYMAP_DATA_DIR": str(tmp_path / "data")}
    env["PYTHONPATH"] = str(Path(__file__).resolve().parents[1] / "src")
    done = subprocess.run(
        [sys.executable, "-m", "tessellate", "--export", str(target), "--leave-private"],
        capture_output=True, text=True, env=env, timeout=90,
    )
    assert done.returncode == 0 and target.exists(), done.stdout + done.stderr


def test_a_space_export_can_leave_its_private_notes_out(client):
    token = client.post("/auth/setup", json={"password": "first-pass"}).json()["token"]
    client.headers.update({"X-Auth-Token": token})
    space = client.post("/spaces", json={"name": "Ledger room"}).json()["id"]
    headers = {"X-Workspace-ID": space}
    made = client.post("/entries", json={"content": "Qarasecret plan"}, headers=headers).json()
    marked = client.post(f"/entries/{made['id']}/privacy", json={"private": True}, headers=headers)
    assert marked.status_code == 200, marked.text
    assert client.get(f"/export/private?kind=folder&space={space}").json() == {"count": 1}
    elsewhere = client.get("/export/private?kind=folder&space=default", headers=headers).json()
    assert elsewhere == {"count": 0}, "not the space asked about"

    def words(query=""):
        got = client.get(f"/spaces/{space}/export{query}")
        with zipfile.ZipFile(io.BytesIO(got.content)) as archive:
            return b"".join(archive.read(n) for n in archive.namelist())

    assert b"Qarasecret" in words()
    assert b"Qarasecret" not in words("?leave_private=true")


def test_the_space_export_asks_first():
    source = frontend_text("private-spaces.js")
    run = source[source.index("async function exportSpace(") :][:1400]
    assert run.index("askPrivateExport(") < run.index("/export?leave_private=")
