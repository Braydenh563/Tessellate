"""Source text: the notice is the page's own function, carved out and run in node; the rest here is behaviour.

Room kept aside for a full disk (`core/spare_room.py`).

Measured on a 60 MB tmpfs filled to its last byte, before any of this: a note, a delete and "Empty the bin" (which the
refusal itself names as the way out) all answered 507, and the app did not start again at all.
"""

from __future__ import annotations

import errno
import json
import subprocess

import pytest

from tessellate.core import deps, diskspace, spare_room, start_check
from tests._app_js import app_js_text, carved_body
from tests._skeleton_dom import needs_node

MB = 1024 * 1024


@pytest.fixture(autouse=True)
def _small(monkeypatch):
    monkeypatch.setattr(spare_room, "SIZE", 64 * 1024)
    spare_room.forget()
    yield
    spare_room.forget()


def _disk(monkeypatch, free: int, kept: int = 24 * MB) -> dict:
    """A disk with `free` bytes left, which gains `kept` once the file set aside is gone."""
    folder = deps.get_config().data_dir
    disk = {"free": free}
    monkeypatch.setattr(
        diskspace, "free_bytes",
        lambda _path: disk["free"] + (0 if spare_room.path(folder).exists() else kept),
    )
    return disk


def test_a_roomy_disk_has_room_set_aside_and_a_nearly_full_one_does_not(tmp_path, monkeypatch):
    monkeypatch.setattr(diskspace, "free_bytes", lambda _path: 500 * MB)
    assert spare_room.hold(tmp_path)
    assert spare_room.path(tmp_path).stat().st_size == spare_room.SIZE
    spare_room.give(tmp_path)
    monkeypatch.setattr(diskspace, "free_bytes", lambda _path: 5 * MB)
    assert not spare_room.hold(tmp_path)
    assert not spare_room.path(tmp_path).exists()


def test_a_note_still_saves_when_the_disk_fills(client, monkeypatch):
    monkeypatch.setattr(diskspace, "free_bytes", lambda _path: 500 * MB)
    folder = deps.get_config().data_dir
    spare_room.hold(folder)
    _disk(monkeypatch, 0)
    saved = client.post("/entries", json={"content": "Written on a full disk"})
    assert saved.status_code == 201, saved.text
    assert not spare_room.path(folder).exists()
    assert int(saved.headers["X-Low-Disk"]) == 24 * MB
    check = client.get("/backups/integrity").json()
    assert check["low_disk"] == 24 * MB


def test_the_room_kept_is_not_spent_on_a_picture(client, monkeypatch):
    monkeypatch.setattr(diskspace, "free_bytes", lambda _path: 500 * MB)
    spare_room.hold(deps.get_config().data_dir)
    monkeypatch.setattr(spare_room, "SIZE", 24 * MB)
    _disk(monkeypatch, 0)
    refused = client.post("/media/upload", files={"file": ("a.png", b"x" * (5 * MB), "image/png")})
    assert refused.status_code == 507


def test_the_last_of_it_is_for_making_room(client, monkeypatch):
    note = client.post("/entries", json={"content": "To be binned"}).json()
    monkeypatch.setattr(diskspace, "free_bytes", lambda _path: 500 * MB)
    spare_room.hold(deps.get_config().data_dir)
    _disk(monkeypatch, 0, kept=MB)
    refused = client.post("/entries", json={"content": "No room for this"})
    assert refused.status_code == 507
    binned = client.delete(f"/entries/{note['id']}")
    assert binned.status_code < 300
    emptied = client.post("/recycle-bin/empty")
    assert emptied.status_code == 200 and emptied.json()["removed"] == 1


def test_it_is_set_aside_again_once_there_is_room(client, monkeypatch):
    monkeypatch.setattr(diskspace, "free_bytes", lambda _path: 500 * MB)
    folder = deps.get_config().data_dir
    spare_room.hold(folder)
    disk = _disk(monkeypatch, 0)
    client.post("/entries", json={"content": "one"})
    disk["free"] = 500 * MB
    after = client.post("/entries", json={"content": "two"})
    assert "X-Low-Disk" not in after.headers
    assert spare_room.path(folder).exists()
    check = client.get("/backups/integrity").json()
    assert check["low_disk"] is None


def test_the_app_opens_on_a_full_disk(tmp_path, monkeypatch):
    monkeypatch.setattr(diskspace, "free_bytes", lambda _path: 500 * MB)
    spare_room.hold(tmp_path)

    def full(path):
        if spare_room.path(tmp_path).exists():
            raise OSError(errno.ENOSPC, "No space left on device")
        path.write_bytes(b"0")

    monkeypatch.setattr(start_check, "_probe", full)
    assert start_check.folder_trouble(tmp_path) == ""
    assert not spare_room.path(tmp_path).exists()


def test_a_backup_waits_rather_than_eat_the_room_kept(client, monkeypatch):
    monkeypatch.setattr(diskspace, "free_bytes", lambda _path: 500 * MB)
    spare_room.hold(deps.get_config().data_dir)
    monkeypatch.setattr(spare_room, "SIZE", 24 * MB)
    _disk(monkeypatch, 0)
    client.post("/entries", json={"content": "one"})
    refused = client.post("/backups")
    assert refused.status_code == 507


@needs_node
def test_the_notice_comes_once_and_goes_with_the_last_change_it_is_true_of():
    script = f"""
      const said = [];
      const toast = (words) => said.push(words);
      toast.over = (about) => said.push("over " + about);
      const openSettingsModal = (tab, id) => said.push(tab + " " + id);
      const toastAction = (words, label, run, opts) => {{ said.push(label + " " + opts.about + " " + opts.sticky); run(); }};
      const lazyScript = () => ({{ then: (run) => run() }});
      {carved_body(app_js_text(), "sayLowDisk")}
      {carved_body(app_js_text(), "lowDisk")}
      lowDisk.on = false;
      for (const left of [null, "24000000", "23000000", null, undefined]) lowDisk(left);
      console.log(JSON.stringify(said));
    """
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True, timeout=30).stdout
    said = json.loads(out)
    assert said[0] == "Find room low-disk true"
    # What takes the space, each kind a link to where it is cleared, not "Back up now", which a full disk refuses.
    assert said[1] == "about storage-bar"
    assert said[2] == "over low-disk"
    assert len(said) == 4 and "room" in said[3]


def test_room_is_set_aside_once_there_is_some_though_the_start_had_none(client, monkeypatch):
    """Only a disk known to have filled made it again: a start at 80 MB free, or a deleted file, left none until a restart."""
    monkeypatch.setattr(diskspace, "free_bytes", lambda _path: 20 * MB)
    folder = deps.get_config().data_dir
    spare_room.path(folder).unlink(missing_ok=True)
    assert not spare_room.hold(folder)
    monkeypatch.setattr(diskspace, "free_bytes", lambda _path: 500 * MB)
    assert spare_room.left(folder) is None and spare_room.path(folder).exists()
    spare_room.path(folder).unlink()
    assert spare_room.left(folder) is None and spare_room.path(folder).exists()
