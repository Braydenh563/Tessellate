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


def test_read_only_reattaches_the_disk_read_only(disk, tmp_path):
    """A deny rule on the folder did not stop a write on the Windows runner (run 52079798341): the disk itself must refuse."""
    module, ran = disk
    assert module.writable(tmp_path, False)
    said = [line for lines in ran for line in lines]
    assert said.index("detach vdisk") < said.index("attach vdisk readonly")
    ran.clear()
    assert module.writable(tmp_path, True)
    said = [line for lines in ran for line in lines]
    assert said.index("detach vdisk") < said.index("attach vdisk")
