"""A hung step on the way out ends the process and says where it hung (L-general-10840)."""

from __future__ import annotations

import subprocess
import sys
import textwrap
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

HUNG = """
    import logging, sys, time
    from tessellate import launcher_relaunch as relaunch
    from tessellate.core import instance_lock, jobs  # the lock is imported on the way out: not on the clock here

    logging.basicConfig(stream=sys.stdout)

    def stuck_step():
        time.sleep(60)

    jobs.stop_all = stuck_step
    relaunch.EXIT_DEADLINE = 3  # a busy runner took over half a second to reach the step
    relaunch._stop_background_work()
    print("returned")
"""


def test_a_hung_exit_is_ended_and_its_stack_logged(tmp_path: Path) -> None:
    env = {"PYTHONPATH": str(ROOT / "src"), "TESSELLATE_DATA_DIR": str(tmp_path), "PATH": "", "SYSTEMROOT": "C:\\Windows"}
    done = subprocess.run([sys.executable, "-c", textwrap.dedent(HUNG)], env=env, capture_output=True, text=True,
                          timeout=30, check=False)
    assert done.returncode == 0, done.stderr
    assert "stuck_step" in done.stdout and "returned" not in done.stdout


def test_a_run_that_is_not_the_program_arms_nothing() -> None:
    from tessellate import launcher_relaunch

    assert launcher_relaunch.EXIT_DEADLINE is None
