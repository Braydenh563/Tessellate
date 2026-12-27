"""The small disk the bad days fill and turn read-only, on Windows, with diskpart faked."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "small_disk.py"


@pytest.fixture()
def disk(monkeypatch):
    spec = importlib.util.spec_from_file_location("small_disk_probe", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    ran: list[tuple[str, ...]] = []
    monkeypatch.setattr(module, "_diskpart", lambda *lines: ran.append(lines) or True)
    monkeypatch.setattr(module, "os", type("Windows", (), {"name": "nt", "path": module.os.path}))
    return module, ran


def test_read_only_is_the_disks_own(disk, tmp_path):
    """A deny rule did not stop a write on the Windows runner (run 52079798341), and `select vdisk` left nothing for
    `attributes` to act on ("There is no disk selected", run 52086815409)."""
    module, ran = disk
    assert module.writable(tmp_path, False) and ran[-1] == (f'select volume="{tmp_path}"', "attributes volume set readonly")
    assert module.writable(tmp_path, True) and ran[-1][-1] == "attributes volume clear readonly"


def test_an_image_still_held_says_whether_it_is_attached(disk, tmp_path, monkeypatch, capsys):
    module, _ = disk
    monkeypatch.setattr(module.Path, "unlink", lambda self, missing_ok=False: (_ for _ in ()).throw(PermissionError()))
    monkeypatch.setattr(module.time, "sleep", lambda seconds: None)
    asked: list[list[str]] = []
    monkeypatch.setattr(module.subprocess, "run", lambda command, **_: asked.append(command) or type("Done", (), {"returncode": 0, "stdout": "False\n"}))
    module.umount(tmp_path)
    assert "Dismount-DiskImage" in asked[0][-1] and "left behind, attached False:" in capsys.readouterr().out
