"""Source text: the lock files under requirements/extras are text, and the rule is what they contain (names, hashes, pins); the install command is run in the last test.

Every pip extra installs from a hashed lock (L-world-class-691, SECURITY.md T23).

`requirements/extras/<id>.txt` is a universal lock (`scripts/lock_extras.py`, uv) resolved against
requirements.txt plus EXTRA_BOUNDS. `_run_install` passes pip `--require-hashes --no-deps -r <lock>`, so a
package swapped on the index after the lock was written fails the hash check instead of installing."""

from __future__ import annotations

import re

import pytest
from packaging.requirements import Requirement
from packaging.version import Version

from tessellate.core import extras

PIP = [e for e in extras.EXTRAS if e.kind == "pip"]
PIN = re.compile(r"^([A-Za-z0-9_.-]+)==([^\s;\\]+)", re.M)


def _pins(text: str) -> dict[str, str]:
    return {extras._canonical(m.group(1)): m.group(2) for m in PIN.finditer(text)}


def _bounds() -> dict[str, Requirement]:
    """requirements.txt and EXTRA_BOUNDS as requirements; the marker-split numpy lines are tested for both."""
    out: dict[str, list[Requirement]] = {}
    text = extras._REQUIREMENT_EXTRAS_RE.sub("", extras._requirements_path().read_text(encoding="utf-8"))
    for line in [*text.splitlines(), *extras.EXTRA_BOUNDS]:
        line = line.split("#")[0].strip()
        if line:
            req = Requirement(line)
            out.setdefault(extras._canonical(req.name), []).append(req)
    return out


@pytest.mark.parametrize("extra", PIP, ids=lambda e: e.id)
def test_every_pip_extra_has_a_lock_that_names_its_packages(extra):
    path = extras._lock_path(extra)
    assert path.is_file(), f"run python scripts/lock_extras.py: no lock for {extra.id}"
    pins = _pins(path.read_text(encoding="utf-8"))
    for package in extra.packages:
        assert extras._canonical(Requirement(package).name) in pins, f"{package} missing from {path.name}"


@pytest.mark.parametrize("extra", PIP, ids=lambda e: e.id)
def test_every_pin_has_hashes(extra):
    text = extras._lock_path(extra).read_text(encoding="utf-8")
    blocks = re.split(r"\n(?=[A-Za-z0-9_.-]+==)", text.strip())
    assert blocks and all(re.search(r"--hash=sha256:[0-9a-f]{64}", b) for b in blocks)


@pytest.mark.parametrize("extra", PIP, ids=lambda e: e.id)
def test_lock_pins_agree_with_requirements_and_the_extra_bounds(extra):
    """A base package in a lock stays inside the range requirements.txt gives it (no marker evaluation needed:
    a version must satisfy at least one of a package's lines, as numpy's two python-version lines)."""
    bounds = _bounds()
    for name, version in _pins(extras._lock_path(extra).read_text(encoding="utf-8")).items():
        if name in bounds:
            assert any(r.specifier.contains(Version(version), prereleases=True) for r in bounds[name]), (
                f"{extra.id}: {name}=={version} breaks {[str(r) for r in bounds[name]]}"
            )


def test_a_stale_lock_is_a_failed_install_not_an_unhashed_one(monkeypatch, tmp_path):
    monkeypatch.setattr(extras, "_lock_path", lambda extra: tmp_path / "missing.txt")
    monkeypatch.setattr(extras, "_pip_base_command", lambda: ["pip"])
    ran = []
    monkeypatch.setattr(extras.subprocess, "Popen", lambda *a, **k: ran.append(a))
    extras._run_install(extras.EXTRAS_BY_ID["voice"])
    assert not ran and extras._state.outcome == "failed" and "missing from this build" in extras._state.step


def test_install_passes_the_lock_with_require_hashes_and_no_deps(monkeypatch):
    seen = {}

    class _Capture:
        def __init__(self, command, **kwargs):
            seen["command"] = command
            self.stdout = []

        def wait(self):
            return 0

    monkeypatch.setattr(extras, "_pip_base_command", lambda: ["pip"])
    monkeypatch.setattr(extras.subprocess, "Popen", _Capture)
    extras._run_install(extras.EXTRAS_BY_ID["voice"])
    command = seen["command"]
    assert "--require-hashes" in command and "--no-deps" in command
    assert command[command.index("-r") + 1] == str(extras._lock_path(extras.EXTRAS_BY_ID["voice"]))
    assert "faster-whisper" not in command, "names are in the lock, not on the command line"
