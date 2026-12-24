"""Naming several test files on the command line runs those files and reads the folder once (L-general-3701)."""

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TWO = ["tests/eval/test_eval_harness.py", "tests/test_by_month.py"]


def _collect(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, "-m", "pytest", "--collect-only", "-q", "-p", "no:cacheprovider", *args],
                          cwd=ROOT, capture_output=True, text=True, timeout=100)


def test_two_files_are_the_two_files():
    done = _collect("-v", *TWO)
    seen = {line.split("::")[0] for line in done.stdout.splitlines() if "::" in line}
    assert done.returncode == 0 and seen == set(TWO), done.stdout[-600:]


def test_a_file_that_is_not_there_is_still_said():
    done = _collect(TWO[0], "tests/test_no_such_file.py")
    assert done.returncode != 0 and "test_no_such_file.py" in done.stdout + done.stderr


class _Config:
    def __init__(self, *args: str):
        self.args, self.option = list(args), type("Option", (), {"named_files": None})()
        self.invocation_params = type("Params", (), {"dir": ROOT})()


def test_one_scan_however_many_files_and_a_test_id_is_left_alone():
    from tests.conftest import _one_scan

    many, one_test = _Config(*TWO), _Config(TWO[0], f"{TWO[1]}::test_x")
    _one_scan(many)
    _one_scan(one_test)
    assert many.args == [str(ROOT / "tests")] and many.option.named_files == ["eval/test_eval_harness.py", "test_by_month.py"]
    assert one_test.args == [TWO[0], f"{TWO[1]}::test_x"] and one_test.option.named_files is None
