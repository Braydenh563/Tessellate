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
    """A deny rule did not stop a write on the Windows runner (run 52079798341), nor could the image be attached again."""
    module, ran = disk
    assert module.writable(tmp_path, False) and ran[-1][-1] == "attributes disk set readonly"
    assert module.writable(tmp_path, True) and ran[-1][-1] == "attributes disk clear readonly"
