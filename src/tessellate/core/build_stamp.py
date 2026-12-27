"""Which build is running, since when, and whether its data folder is writable.

`/health` and Settings, About show these (L-general-6) so a report from an old
checkout, or a notebook folder that went read-only, is answered from the build
line instead of guessed at. The commit is a stamp, not a measurement: the
environment variable (set by the Docker build or the packaging step), then a
`SOURCE_COMMIT` file beside the package (`<commit> [YYYY-MM-DD]`), then the
checkout's own `.git`, read without running `git`. Its day comes from the same
stamp, else from `git` when it is installed (a commit's date is compressed, often
packed). None of those is the person's data.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
from functools import cache
from pathlib import Path

from tessellate.core import clock

#: When this process started, to the second, UTC. Module-level so every call agrees.
STARTED_AT = clock.utc().strftime("%Y-%m-%dT%H:%M:%SZ")

_PACKAGE = Path(__file__).resolve().parent.parent
_ROOT = Path(__file__).resolve().parents[3]
_STAMP_FILES = (_PACKAGE / "SOURCE_COMMIT", _PACKAGE.parent.parent / "SOURCE_COMMIT")
_SHA = re.compile(r"^[0-9a-f]{40}$")
_HEX = re.compile(r"^[0-9a-f]+$")
_DAY = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _git_dir(root: Path) -> Path | None:
    dot = root / ".git"
    if dot.is_dir():
        return dot
    # A worktree's `.git` is a file naming its real folder.
    if dot.is_file():
        text = dot.read_text(encoding="utf-8", errors="replace").strip()
        if text.startswith("gitdir:"):
            return (root / text.split(":", 1)[1].strip()).resolve()
    return None


def _head_commit(git: Path) -> str:
    head = (git / "HEAD").read_text(encoding="utf-8", errors="replace").strip()
    if not head.startswith("ref:"):
        return head
    ref = head.split(":", 1)[1].strip()
    # A worktree keeps its HEAD here and its refs in the main repository.
    common = git / "commondir"
    shared = (git / common.read_text(encoding="utf-8").strip()).resolve() if common.is_file() else git
    for base in (git, shared):
        loose = base / ref
        if loose.is_file():
            return loose.read_text(encoding="utf-8", errors="replace").strip()
    packed = shared / "packed-refs"
    if packed.is_file():
        for line in packed.read_text(encoding="utf-8", errors="replace").splitlines():
            if line.endswith(" " + ref):
                return line.split(" ", 1)[0]
    return ""


def _read_git(root: Path) -> str:
    try:
        git = _git_dir(root)
        found = _head_commit(git) if git else ""
    except OSError:
        return ""
    return found if _SHA.match(found) else ""


def _git_head() -> str:
    """This checkout's HEAD, or "" for a build that carries no history."""
    return _read_git(_ROOT)


def _clean(value: str) -> str:
    """A full 40-digit commit as it is; a shorter stamp cut to 12; anything else nothing."""
    value = value.strip().lower()
    if _SHA.match(value):
        return value
    return value[:12] if _HEX.match(value) else ""


def _stamped() -> tuple[str, str]:
    """`(commit, day)` the build was stamped with: the environment, then a stamp file; "" for what neither says."""
    found = _clean(os.getenv("TESSELLATE_SOURCE_COMMIT", ""))
    if found:
        return found, os.getenv("TESSELLATE_SOURCE_DATE", "").strip()[:10]
    for stamp in _STAMP_FILES:
        try:
            words = stamp.read_text(encoding="utf-8").split()
        except OSError:
            continue
        if words and _clean(words[0]):
            return _clean(words[0]), words[1][:10] if len(words) > 1 else ""
    return "", ""


@cache
def source_commit(root: Path = _ROOT) -> str:
    """The commit this code came from, or "" (an installed build that carries no history)."""
    return _stamped()[0] or (_git_head() if root == _ROOT else _read_git(root))


@cache
def source_date(root: Path = _ROOT) -> str:
    """The day that commit was made, `YYYY-MM-DD`, or "" when neither the stamp nor `git` can say."""
    commit, day = _stamped()
    git = shutil.which("git")
    if not commit and git and (commit := source_commit(root)):
        try:
            #: A fixed argument list and a commit `_read_git` matched as 40 hex digits.
            done = subprocess.run(
                [git, "-C", str(root), "show", "-s", "--format=%cd", "--date=short", commit],
                capture_output=True, text=True, timeout=5, check=False, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            day = done.stdout.strip()
        except (OSError, subprocess.SubprocessError):
            return ""
    return day if _DAY.match(day) else ""


def data_dir_writable(path: str | os.PathLike[str]) -> bool:
    """Whether the folder exists and this process may create files in it (a full
    disk or a read-only mount reads as False)."""
    return Path(path).is_dir() and os.access(path, os.W_OK | os.X_OK)
