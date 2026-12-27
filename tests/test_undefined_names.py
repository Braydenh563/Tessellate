"""No frontend file uses another function's local.

2026-12-27: three pieces moved out of a function without a local they read. Every toast, a press on a day of the
Timeline's strip and a picture's menu each threw "x is not defined", and no test that read the source saw it.
"""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="needs node")


def _found(folder: Path) -> list[str]:
    run = subprocess.run(
        ["node", "--expose-internals", "--no-warnings", str(ROOT / "tests" / "undefined_names.js"), str(folder)],
        capture_output=True, text=True, encoding="utf-8", timeout=120)
    assert run.returncode == 0, run.stderr[-1500:]
    return run.stdout.split("\n")[:-1]


def test_no_file_uses_a_local_of_another_function():
    assert _found(ROOT / "frontend" / "js") == [], "handed over as a parameter, or worked out again where it is used"


def test_the_check_sees_a_local_left_behind(tmp_path):
    (tmp_path / "a.js").write_text(
        "function place() { const modal = 1; settle(); return modal; }\n"
        "function settle() { if (modal) hold(); }\n"
        "function hold({ shared } = {}) { return shared; }\n", encoding="utf-8")
    (tmp_path / "b.js").write_text("let shared = 2;\nfunction read() { return shared; }\n", encoding="utf-8")
    assert _found(tmp_path) == ["a.js:2 modal"]


def test_the_check_sees_a_function_that_is_gone(tmp_path):
    """2026-12-27: each side of a merge dropped another of two like copies of `noteClampRefit`, and it took both out."""
    (tmp_path / "a.js").write_text(
        "function open() { refit(); matchMedia('print'); if (typeof extra === 'function') extra(); }\n", encoding="utf-8")
    assert _found(tmp_path) == ["a.js:1 refit"]
