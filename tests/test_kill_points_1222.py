"""Killed, or told the disk is full, part way through a save, an attachment or a
restore, the app still has every word (L-general-3307). A thinned set of
`scripts/kill_points.py`, which each release runs whole."""

import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.skipif(not hasattr(os, "fork"), reason="the script forks a process per step")
@pytest.mark.parametrize("mode", [[], ["--fail"]], ids=["killed", "disk-full"])
def test_no_step_of_a_write_loses_a_word(mode, tmp_path):
    ran = subprocess.run(
        [sys.executable, "scripts/kill_points.py", "save", "attach", "restore_zip", "--every", "14", *mode],
        cwd=ROOT, capture_output=True, text=True, timeout=300, check=False,
        env={**os.environ, "PYTHONPATH": f"src{os.pathsep}.", "TMPDIR": str(tmp_path)},
    )
    assert ran.returncode == 0, ran.stdout[-3000:] + ran.stderr[-1500:]
    assert ran.stdout.count(" lost   0") == 3
