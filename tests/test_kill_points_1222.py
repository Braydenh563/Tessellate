"""Killed, or told the disk is full, part way through a write, or through the first
start on an older version's notebook, the app still has every word (L-general-3307,
L-general-6552). A thinned set of `scripts/kill_points.py`, which each release runs whole."""

import gzip
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
pytestmark = pytest.mark.skipif(not hasattr(os, "fork"), reason="the script forks a process per step")
MODES = pytest.mark.parametrize("mode", [[], ["--fail"]], ids=["killed", "disk-full"])


def _run(tmp_path: Path, *args: str) -> str:
    ran = subprocess.run(
        [sys.executable, "scripts/kill_points.py", *args],
        cwd=ROOT, capture_output=True, text=True, timeout=300, check=False,
        env={**os.environ, "PYTHONPATH": f"src{os.pathsep}.", "TMPDIR": str(tmp_path)},
    )
    assert ran.returncode == 0, ran.stdout[-3000:] + ran.stderr[-1500:]
    return ran.stdout


@MODES
@pytest.mark.parametrize("names", [
    ("save", "attach", "restore_zip"),
    ("doc", "doc_delete", "board_add", "board_move", "board_delete", "chat"),
    ("delete", "empty_bin", "merge", "tag", "space"),
], ids=lambda names: names[0])
def test_no_step_of_a_write_loses_a_word(mode, names, tmp_path):
    assert _run(tmp_path, *names, "--every", "14", *mode).count(" lost   0") == len(names)


@MODES
@pytest.mark.parametrize("release", ["0.1.0", "0.3.2"])
def test_a_first_start_on_an_old_notebook_can_end_anywhere(mode, release, tmp_path):
    old = tmp_path / "old"
    old.mkdir()
    packed = ROOT / "tests" / "fixtures" / f"notebook_v{release}.db.gz"
    (old / "memorymap.db").write_bytes(gzip.decompress(packed.read_bytes()))  # brand: keep
    assert " lost   0" in _run(tmp_path, "--from", str(old), "--every", "90", *mode)


def test_a_name_it_does_not_know_runs_nothing(tmp_path):
    ran = subprocess.run(
        [sys.executable, "scripts/kill_points.py", "--help"], cwd=ROOT, capture_output=True, text=True, timeout=60, check=False,
        env={**os.environ, "PYTHONPATH": f"src{os.pathsep}.", "TMPDIR": str(tmp_path)},
    )
    assert ran.returncode == 2 and "scenarios: save" in ran.stdout
