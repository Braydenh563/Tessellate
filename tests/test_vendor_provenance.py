"""frontend/vendor/PROVENANCE.json records every vendored file's sha256 and size
(L-general-4), so a bundle edited by hand, swapped, or added without a record is
caught here. Regenerate with `python scripts/vendor_provenance.py`."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

VENDOR = Path(__file__).resolve().parent.parent / "frontend" / "vendor"
RECORD = json.loads((VENDOR / "PROVENANCE.json").read_text(encoding="utf-8"))


def _files() -> dict[str, Path]:
    return {p.relative_to(VENDOR).as_posix(): p for p in VENDOR.rglob("*") if p.is_file() and p.name != "PROVENANCE.json"}


def test_every_vendored_file_is_recorded_and_no_record_is_stale() -> None:
    on_disk, recorded = set(_files()), set(RECORD["files"])
    assert on_disk == recorded, {"unrecorded": sorted(on_disk - recorded), "missing": sorted(recorded - on_disk)}


def test_each_recorded_hash_and_size_match_the_file() -> None:
    wrong = []
    for rel, path in _files().items():
        entry = RECORD["files"].get(rel)
        if entry and (entry["sha256"] != hashlib.sha256(path.read_bytes()).hexdigest() or entry["size"] != path.stat().st_size):
            wrong.append(rel)
    assert not wrong, f"changed since PROVENANCE.json: {wrong} (run python scripts/vendor_provenance.py)"


def test_each_file_names_a_library_with_a_version_upstream_and_licence() -> None:
    libs = {lib["library"]: lib for lib in RECORD["libraries"]}
    for rel, entry in RECORD["files"].items():
        lib = libs.get(entry["library"])
        assert lib, f"{rel} names no library in docs/THIRD_PARTY.md"
        assert lib["version"] and lib["upstream"].startswith("http") and lib["licence"], lib["library"]
