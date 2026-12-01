"""L-general-4: frontend/vendor/PROVENANCE.json names every vendored file with
its hash, size, library, version, upstream, licence and notice, and the bytes
in the repository are the bytes it names. The hashes are recomputed here, so a
vendored file edited by hand (or swapped for a different build) fails until the
manifest is regenerated with `python scripts/vendor_provenance.py` and the
change is reviewed."""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
VENDOR = ROOT / "frontend" / "vendor"
_DATA = json.loads((VENDOR / "PROVENANCE.json").read_text(encoding="utf-8"))
ENTRIES = _DATA["files"] if isinstance(_DATA, dict) else _DATA


def _rel(path: str) -> str:
    """A manifest path as it sits under frontend/vendor/."""
    return path.removeprefix("frontend/vendor/")


def test_every_vendored_file_is_listed_once_and_nothing_else():
    on_disk = {
        p.relative_to(VENDOR).as_posix()
        for p in VENDOR.rglob("*")
        if p.is_file() and p.name != "PROVENANCE.json" and "__pycache__" not in p.parts
    }
    listed = [_rel(e["path"]) for e in ENTRIES]
    assert sorted(listed) == sorted(on_disk) and len(set(listed)) == len(listed)


@pytest.mark.parametrize("entry", ENTRIES, ids=lambda e: e["path"])
def test_the_hash_and_size_match_the_file(entry):
    """The check is of bytes on disk against the manifest, so it reads both."""
    data = (VENDOR / _rel(entry["path"])).read_bytes()
    assert hashlib.sha256(data).hexdigest() == entry["sha256"], f"{entry['path']} changed: rerun scripts/vendor_provenance.py"
    assert len(data) == entry["size"], entry["path"]


def test_every_entry_names_its_library_licence_upstream_version_and_notice():
    for entry in ENTRIES:
        assert entry["library"] and entry["licence"] and entry["version"], entry["path"]
        assert entry["upstream"].startswith("https://"), entry["path"]
        assert (VENDOR / _rel(entry["notice"])).is_file(), entry["path"]


def test_the_manifest_is_what_the_script_writes_now():
    """A credits row edited without rerunning the script is caught here."""
    done = subprocess.run([sys.executable, "scripts/vendor_provenance.py", "--check"], cwd=ROOT, capture_output=True, text=True)
    assert done.returncode == 0, done.stdout
