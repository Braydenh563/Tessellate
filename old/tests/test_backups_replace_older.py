"""Audit 2026-12-22: backups made before a note was sealed keep its text readable.

`POST /backups/replace` takes a fresh backup first and only then deletes the ones named.
"""

import json
import re
import shutil
import subprocess

import pytest

from tessellate.core import backup, deps
from tests._app_js import frontend_text


def test_named_backups_are_replaced_by_a_fresh_one(client):
    old = [client.post("/backups").json()["name"] for _ in range(2)]
    done = client.post("/backups/replace", json={"names": old})
    assert done.status_code == 200, done.text
    assert done.json()["deleted"] == 2
    kept = client.get("/backups").json()
    assert [b["name"] for b in kept] == [done.json()["name"]]


def test_the_copies_in_the_second_folder_go_too(client, tmp_path):
    aside = tmp_path / "aside"
    aside.mkdir()
    deps.get_config().set_preference("backup_copy_dir", str(aside))
    old = client.post("/backups").json()["name"]
    assert (aside / old).exists()
    fresh = client.post("/backups/replace", json={"names": [old]}).json()
    assert [p.name for p in backup._snapshots(aside)] == [fresh["name"]]
    assert fresh["kept_elsewhere"] == ""


def test_nothing_is_deleted_when_the_fresh_backup_fails(client, monkeypatch):
    old = client.post("/backups").json()["name"]

    def full(*args, **kwargs):
        raise OSError(28, "No space left on device")

    monkeypatch.setattr(backup, "compress_file", full)
    refused = client.post("/backups/replace", json={"names": [old]})
    assert refused.status_code == 507
    kept = client.get("/backups").json()
    assert [b["name"] for b in kept] == [old]


def test_a_name_outside_the_backups_folder_is_left_alone(client):
    outside = deps.get_config().data_dir / "preferences.json"
    outside.touch()
    done = client.post("/backups/replace", json={"names": ["../preferences.json"]})
    assert done.status_code == 200 and done.json()["deleted"] == 0
    assert outside.exists()


def test_the_second_folder_keeps_its_copies_when_the_fresh_one_does_not_reach_it(client, tmp_path, monkeypatch):
    """Review 2026-12-22: ENOSPC there, and the only copies on that drive were still deleted."""
    aside = tmp_path / "aside"
    aside.mkdir()
    deps.get_config().set_preference("backup_copy_dir", str(aside))
    old = client.post("/backups").json()["name"]

    def full(*args, **kwargs):
        raise OSError(f"could not copy to {aside}: No space left on device")

    monkeypatch.setattr(backup, "_copy_aside", full)
    done = client.post("/backups/replace", json={"names": [old]}).json()
    assert (aside / old).exists()
    assert "No space left" in done["kept_elsewhere"]
    assert done["deleted"] == 1


# --- the dialog (skills.js `offerFreshBackup`) ---------------------------------


def _dialog(answer: bool, *, settings_open: bool = True) -> dict:
    """The two real functions run with the app around them stubbed."""
    skills = frontend_text("skills.js")
    data = frontend_text("settings-data.js")
    offer = re.search(r"^async function offerFreshBackup\(.*?^\}", skills, re.S | re.M)
    now = re.search(r"^( *)async function backupNow\(.*?^\1\}", data, re.S | re.M)
    assert offer and now, "the offer or the backup job is gone"
    held = [{"name": "tessellate-old.db.gz", "created_at": "2026-01-01T00:00:00"}]
    script = f"""
const said = {{ asked: [], posts: [], toasts: [], redrawn: 0 }};
async function apiJson(path, options = {{}}) {{
  if (options.method === "POST") {{ said.posts.push([path, JSON.parse(options.body)]); return {{ kept_elsewhere: "" }}; }}
  return {json.dumps(held)};
}}
async function confirmDialog(text) {{ said.asked.push(text); return {json.dumps(answer)}; }}
function toast(text) {{ said.toasts.push(text); }}
function renderBackups() {{ said.redrawn += 1; }}
function $(id) {{ return {json.dumps(settings_open)} ? {{}} : null; }}
{now.group(0)}
{offer.group(0)}
offerFreshBackup().then(() => process.stdout.write(JSON.stringify(said)));
"""
    done = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True)
    return json.loads(done.stdout)


needs_node = pytest.mark.skipif(not shutil.which("node"), reason="needs node")


@needs_node
def test_the_dialog_says_deleted_notes_go_with_the_old_backups():
    said = _dialog(False)
    assert "note deleted since" in said["asked"][0]
    assert said["posts"] == []


@needs_node
def test_replacing_redraws_the_settings_list():
    said = _dialog(True)
    assert said["posts"] == [["/backups/replace", {"names": ["tessellate-old.db.gz"]}]]
    assert said["redrawn"] == 1
    assert _dialog(True, settings_open=False)["redrawn"] == 0


def test_copies_only_in_the_second_folder_are_offered_and_deleted(client, tmp_path):
    """Retention prunes the two folders apart, so a stale copy can be in the second one alone."""
    from tessellate.core import deps

    aside = tmp_path / "second"
    aside.mkdir()
    deps.get_config().set_preference("backup_copy_dir", str(aside))
    stale = "tessellate-20200101-000000.db.gz"
    (aside / stale).write_bytes(b"old words")
    (aside / "holiday.db.gz").write_bytes(b"not one of ours")
    assert stale not in [c["name"] for c in client.get("/backups").json()]
    offered = [c["name"] for c in client.get("/backups?elsewhere=true").json()]
    assert stale in offered and "holiday.db.gz" not in offered
    done = client.post("/backups/replace", json={"names": offered}).json()
    assert not (aside / stale).exists() and done["deleted"] >= 1, done
    assert (aside / "holiday.db.gz").exists()


def test_a_name_asked_for_twice_is_deleted_and_counted_once(client):
    old = client.post("/backups").json()["name"]
    done = client.post("/backups/replace", json={"names": [old, old, "tessellate-20200101-000000.db.gz"]}).json()
    assert done["deleted"] == 1, done
