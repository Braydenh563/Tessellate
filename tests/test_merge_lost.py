"""scripts/merge_lost.py: a button one side added and the merge dropped is named; one the other side took out is not."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "merge_lost.py"
WHO = {f"GIT_{role}_{part}": "t@example.com" for role in ("AUTHOR", "COMMITTER") for part in ("NAME", "EMAIL")}


def _git(repo: Path, *args: str) -> None:
    subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True, env={**os.environ, **WHO})


def _write(repo: Path, *ids: str) -> None:
    (repo / "frontend" / "page.html").write_text("".join(f'<p id="{i}"></p>\n' for i in ids), encoding="utf-8")


def _merged(tmp_path: Path, *result: str) -> subprocess.CompletedProcess[str]:
    (tmp_path / "frontend").mkdir()
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "a.py").write_text("def kept():\n    pass\n", encoding="utf-8")
    _write(tmp_path, "both", "old")
    _git(tmp_path, "init", "-q", "-b", "ours")
    _git(tmp_path, "add", "-A")
    _git(tmp_path, "commit", "-qm", "base")
    _git(tmp_path, "checkout", "-qb", "theirs")
    _write(tmp_path, "both")  # they take "old" out on purpose
    _git(tmp_path, "commit", "-qam", "theirs")
    _git(tmp_path, "checkout", "-q", "ours")
    _write(tmp_path, "both", "old", "new-button")
    _git(tmp_path, "commit", "-qam", "ours")
    _git(tmp_path, "merge", "-q", "--no-commit", "-s", "ours", "theirs")
    _write(tmp_path, *result)
    _git(tmp_path, "commit", "-qam", "merge")
    return subprocess.run([sys.executable, str(SCRIPT)], cwd=tmp_path, capture_output=True, text=True)


def test_a_button_the_merge_dropped_is_named(tmp_path):
    ran = _merged(tmp_path, "both")
    assert ran.returncode == 1
    assert ran.stdout.splitlines() == ["lost: id new-button (frontend/page.html), from the branch"]


def test_a_merge_that_kept_both_sides_says_nothing(tmp_path):
    ran = _merged(tmp_path, "both", "new-button")
    assert (ran.returncode, ran.stdout) == (0, ""), ran.stderr
