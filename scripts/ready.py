"""What the start scripts ask before every launch: is everything this version needs already in `.venv`?

    .venv/bin/python scripts/ready.py [--window]     the exit code is the answer, see below
    .venv/bin/python scripts/ready.py --installed    pip has just finished: remember the list it worked from

With PARTS it also leaves `.venv/.mm_requirements.txt`, the lines pip is to be given: the app's own, without the
test tools below them (1.8 s of a first install, from a warm cache).

- 0: nothing to do.
- PARTS (1): something requirements.txt names is missing or too old: run pip.
- BROKEN (4), with PARTS: it was all there for this same list, or the last start could not load the app.
- WINDOW (8), with `--window`: the desktop window's own packages are missing.

Python itself ends with 1 on an error and 2 when it cannot open a file, so the start scripts read either as PARTS:
not being able to ask is never taken for "all there".

L-general-8502: a changed requirements.txt used to mean pip's own update, every line and a build of this folder, and
an unchanged one still meant a start of the whole app to see if it loads and pip once more for the window: 5 of the 11
seconds before the window after an update, 2 of 2.2 on any other start. This reads what is installed instead, in one
process. It also puts right the one thing pip was asked to build for: the line that tells `.venv` where this folder is.

Standard library and pip's own copy of `packaging` only: it runs when everything else may be missing.
"""

from __future__ import annotations

import hashlib
import locale
import os
import shutil
import sys
import sysconfig
import tomllib
from importlib import metadata
from pathlib import Path

from pip._vendor.packaging.requirements import Requirement
from pip._vendor.packaging.utils import canonicalize_name

ROOT = Path(__file__).resolve().parents[1]
PARTS, BROKEN, WINDOW = 1, 4, 8
#: Below this line requirements.txt lists what runs the tests; a start needs none of it.
TESTS = "# Tests"
#: Written by the app when it could not be loaded (`__main__._app_broken`); the next start looks again.
FAILED = ".mm_failed"
INSTALLED = ".mm_installed"
LIST = ".mm_requirements.txt"


def needed(text: str) -> list[str]:
    """The requirement lines a start needs."""
    lines = (line.partition(" #")[0].strip() for line in text.split(f"\n{TESTS}\n")[0].splitlines())
    return [line for line in lines if line and not line.startswith(("#", "-"))]


def window_parts(pyproject: str) -> list[str]:
    """The desktop window's packages: pyproject's `desktop` extra. Only Windows has the tray icon the rest is for."""
    listed = tomllib.loads(pyproject)["project"]["optional-dependencies"]["desktop"]
    return listed if os.name == "nt" else [line for line in listed if Requirement(line).name == "pywebview"]


def _whole(dist: metadata.Distribution) -> bool:
    """Whether the package's code is still there: a clean-up or a virus scanner takes files and leaves the entry."""
    record = dist.read_text("RECORD")
    if not record:
        return True
    paths = (line.partition(",")[0] for line in record.splitlines())
    code = [p for p in paths if p.endswith((".pyd", ".so", ".dll", "__init__.py")) and not p.startswith(("..", '"'))]
    return all(os.path.exists(dist.locate_file(p)) for p in code)


def missing(lines: list[str], installed: dict[str, metadata.Distribution]) -> list[str]:
    """The first-hand and second-hand requirements that are absent, the wrong version, or half gone."""
    bad: list[str] = []
    seen: set[tuple[str, frozenset[str]]] = set()
    waiting = [(line, "") for line in lines]
    while waiting:
        line, extra = waiting.pop()
        want = Requirement(line)
        if want.marker and not want.marker.evaluate({"extra": extra}):
            continue
        name = canonicalize_name(want.name)
        if (name, frozenset(want.extras)) in seen:
            continue
        seen.add((name, frozenset(want.extras)))
        dist = installed.get(name)
        if dist is None or not want.specifier.contains(dist.version, prereleases=True) or not _whole(dist):
            bad.append(name)
            continue
        waiting += [(r, e) for r in dist.requires or [] for e in ("", *want.extras)]
    return bad


def said(gone: list[str]) -> str:
    """What the start window says beside Dependencies while pip runs."""
    if not gone:
        return "Checking every package again"
    return f"Adding {', '.join(sorted(gone))}" if len(gone) < 4 else f"Adding {len(gone)} packages, this can take a few minutes"


def link(site: Path, source: Path) -> bool:
    """Point `.venv` at this folder's code. What pip's editable install writes, without the build it needs the
    internet for: a renamed or moved folder starts again offline. True when it had to be written."""
    #: The encoding Python itself reads these files in, for a folder under a name with accents.
    words = "utf-8" if sys.version_info >= (3, 13) else locale.getencoding()
    lines = {f: f.read_text(encoding=words, errors="replace").strip() for f in site.glob("*.pth")}
    if any(Path(said) == source for said in lines.values()):
        return False
    old = next((f for f in lines if f.name.startswith("__editable__.tessellate-")), site / "tessellate.pth")
    old.write_text(f"{source}\n", encoding=words)
    return True


def fingerprint(text: str) -> str:
    return hashlib.sha256("\n".join(needed(text)).encode()).hexdigest()


def main(argv: list[str]) -> int:
    venv = Path(sys.prefix)
    text = (ROOT / "requirements.txt").read_text(encoding="utf-8")
    link(Path(sysconfig.get_path("purelib")), ROOT / "src")
    if "--installed" in argv:
        (venv / INSTALLED).write_text(fingerprint(text), encoding="utf-8")
        return 0
    installed = {canonicalize_name(d.metadata["Name"] or ""): d for d in metadata.distributions()}
    gone = missing(needed(text), installed)
    code = PARTS if gone else 0
    kept = venv / INSTALLED
    if gone and kept.is_file() and kept.read_text(encoding="utf-8", errors="replace").strip() == fingerprint(text):
        code |= BROKEN
    if (venv / FAILED).is_file():
        (venv / FAILED).unlink()
        code |= PARTS | BROKEN
    for name in gone:
        dist = installed.get(name)
        # pip takes the entry as proof that the package is there, so an entry with its files gone goes too.
        if dist is not None and not _whole(dist) and (folder := getattr(dist, "_path", None)):
            shutil.rmtree(folder, ignore_errors=True)
    if code & PARTS:
        (venv / LIST).write_text("\n".join(needed(text)) + "\n", encoding="utf-8")
        print(said(gone))
    if "--window" in argv and missing(window_parts((ROOT / "pyproject.toml").read_text(encoding="utf-8")), installed):
        code |= WINDOW
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
