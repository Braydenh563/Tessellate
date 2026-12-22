"""Optional extras, installed from inside the app.

Asked for directly: *"I want a way to install optional extra dependencies like
faster whisper and other things like maybe markitdown, llama.cpp or smth in the
settings."*

Every one of these is a feature the app already has a button for and cannot
run: the dictation buttons need `faster-whisper`, `python -m tessellate
--desktop` needs `pywebview`, semantic search falls back to keywords without
`fastembed`. Until now the only way to turn one on was a terminal
and a README, which for a local-first app aimed at somebody who is not a
developer is the same as not having the feature.

Three properties this deliberately has:

- **An allowlist, never a free-text package name.** The name arrives from an
  HTTP request. `pip install <whatever the body said>` is arbitrary code
  execution by design, and no amount of validating the string afterwards makes
  that safe: so the request selects an *entry from this file* and the package
  spec is never anything the client sent.
- **It reports the truth about a restart.** A package installed into a running
  interpreter is not importable by it in any way worth relying on, so every
  entry says so rather than pretending the feature is now on.
- **It runs as a background job like everything else**, which means the status
  bar and Settings, Background tasks show it without either of them learning
  anything new: see `routes_tasks.py`.
"""

from __future__ import annotations

import importlib.util
import logging
import os
import re
import shutil
import subprocess  # noqa: S404  # fixed args, no shell; see _install below
import sys
import sysconfig
import tempfile
import threading
import time
from dataclasses import dataclass, field
from collections.abc import Callable
from pathlib import Path

from tessellate.core.extras_translate_data import (
    _TRANSLATE_BASE,
    _TRANSLATE_LANGUAGES,
    _TRANSLATE_PAIRS,
    TRANSLATE_PAIR_EXTRA,  # noqa: F401 (re-exported)
)

from tessellate.core import bundled, bundled_extras, egress, extra_downloads, jobs, ocr, ocr_packs, parse_guard
from tessellate.core.extras_pip import PIP_OFFLINE_MESSAGE, _pip_reason  # noqa: F401 (read as extras.*)
from tessellate.core.subproc import NO_WINDOW
from tessellate.core.extras_table import (  # noqa: F401  (re-exported: callers and tests read them here)
    EXTRAS,
    Extra,
)

#: Reported: a failed install showed "pip exited with code 1. The log above
#: says why." in the Background tasks "Recently finished" history card, with
#: no log anywhere near it. Two separate bugs turned out to be behind that one
#: screenshot:
#:
#: 1. "The log above" was true of exactly one screen, Settings, Extras,
#:    which keeps `_state.log` on screen (`extras-log-wrap`) after the install
#:    stops. The history card renders `taskhistory.record`'s `detail` string
#:    alone, with no log ever attached to it, so the same sentence pointed at
#:    nothing there. Fixed below by folding the actual pip line into the
#:    message itself (`_pip_reason`), so it is self-contained wherever it is
#:    read: the same fix `search/searxng_manager._reason` already used for
#:    its own installer, mirrored here rather than reinvented.
#: 2. A first attempt at this routed pip's output through `logging` (see
#:    `core/logbuffer.py`, which backs Settings, Logs), but only in
#:    `_run_uninstall`'s `finally` block. `_run_install`, the path the report
#:    was actually about, never called `_logger` at all, so a failed install
#:    still never reached Settings, Logs no matter what the panel said.
#:    Never caught because nobody had reproduced a real failure end-to-end
#:    since the change: reproducing one (`tests/test_extras.py`) is what
#:    found it. Both worker functions call `_logger` now.
_logger = logging.getLogger("tessellate.extras")

def find_system_python() -> str | None:
    """A real Python interpreter to hand to `subprocess`, or `None` if
    there isn't one.

    `sys.executable` is right for this in a normal venv/source install, but
    wrong in a *frozen* build (`sys.frozen`, set by PyInstaller):
    `sys.executable` there is the packaged app's own .exe, not a Python
    interpreter, so `[sys.executable, "-m", X, ...]` actually re-launches
    the app with `-m X ...` as if they were *its* own command-line flags.
    `__main__.py`'s argparse (which only knows `--desktop`/`--reset-
    password`) rejects them: confirmed from a real Windows installer
    user's support bundle: `pip install` came back as "unrecognized
    arguments: -m pip install ...", the real answer to two earlier
    "pip exited with code 1/2, no visible output" mysteries, because there
    was never any real pip output, pip was never actually run. The same
    shape reaches `venv` creation too (`search/searxng_install.py`), not
    just pip, which is why this is a general helper rather than living
    inside `_pip_base_command` alone.

    Two callers document why failing outright in frozen mode isn't
    acceptable here: INSTALL.md promises Settings, Packages works with "no
    terminal or Python install required" from the Windows installer, and
    Managed SearXNG's from-source install is offered from that same
    packaged build. So this looks for a real Python already on PATH first
    (common: many people installing an AI-adjacent app like this already
    have one from something else) rather than refusing unconditionally.
    `None` means genuinely none was found, every caller turns that into an
    honest, actionable message instead of the argparse crash.
    """
    if not getattr(sys, "frozen", False):
        return sys.executable
    for command in _python_candidates():
        real = _interpreter_behind(command)
        if real:
            return real
    return None


def _python_candidates() -> list[list[str]]:
    """Every command that might start a Python, in the order to try them.

    `py -3` last and not least: python.org's Windows installer leaves "Add
    python.exe to PATH" unticked by default and installs the `py` launcher
    instead, so the ordinary way of installing Python leaves `python` off
    PATH and `py` on it.
    """
    found = []
    for name in ("python", "python3"):
        path = shutil.which(name)
        if path:
            found.append([path])
    launcher = shutil.which("py")
    if launcher:
        found.append([launcher, "-3"])
    return found


#: Asked of each candidate: prints the interpreter's own path, or nothing for
#: a Python too old to run a current pip.
_PROBE = "import sys; print(sys.executable if sys.version_info >= (3, 8) else '')"


def _interpreter_behind(command: list[str]) -> str | None:
    """The real interpreter a command starts, or None when it starts none.

    **Run, not just found.** Windows 10 and 11 put a `python.exe` on PATH
    before any Python is installed: an App Execution Alias in
    `WindowsApps` that opens the Store and exits 9009. `which` finds it like
    any other file, so the packaged app used to hand it to pip and report a
    pip failure instead of `NO_PYTHON_FOUND_MESSAGE`. And the `py` launcher
    is not an interpreter to pass `-m pip` to on its own terms, so what comes
    back is the path the interpreter reports for itself.
    """
    try:
        done = subprocess.run(  # noqa: S603  # fixed args, no shell
            [*command, "-c", _PROBE],
            capture_output=True,
            text=True,
            timeout=30,
            creationflags=NO_WINDOW,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if done.returncode != 0:
        return None
    lines = (done.stdout or "").strip().splitlines()
    path = lines[-1].strip() if lines else ""
    return path if path and os.path.isfile(path) else None


def frozen_extras_dir() -> Path | None:
    """Where a packaged (frozen) build keeps the extras it installs, or
    `None` outside one.

    **Why a packaged build needs its own folder.** `find_system_python`
    lets pip run, but pip then installs into *that* Python's site-packages,
    which a PyInstaller build never looks in: its `sys.path` is its own
    bundle. So on the Windows installer every extra "installed" and none
    ever imported (owner's packaged-app log: `ModuleNotFoundError: No module
    named 'sentence_transformers'` after the auto-install had run). The
    folder sits in the data directory, beside the notes, and is named for
    the bundled interpreter's version, because a compiled wheel is only
    good for the Python it was built for.
    """
    if not getattr(sys, "frozen", False):
        return None
    from tessellate.core.config import ConfigManager

    tag = f"cp{sys.version_info.major}{sys.version_info.minor}"
    return ConfigManager().data_dir / "python-extras" / tag


def activate_frozen_extras() -> None:
    """Put `frozen_extras_dir()` on `sys.path`, last, so the bundle's own
    copy of a shared library (numpy, say) still wins over the one an extra
    pulled in. Called at start-up and again when an install finishes, so a
    new extra is importable without a restart."""
    target = frozen_extras_dir()
    if target is None:
        return
    target.mkdir(parents=True, exist_ok=True)
    if str(target) not in sys.path:
        sys.path.append(str(target))
    importlib.invalidate_caches()


def _frozen_target_args() -> list[str]:
    """pip's arguments for installing into `frozen_extras_dir()`: binary
    wheels built for the *bundled* interpreter and platform, whatever
    version the system Python that runs pip happens to be. `--only-binary`
    is what pip requires before it will honour `--python-version`, and it is
    right here anyway: a packaged build has no compiler to build a source
    distribution with."""
    target = frozen_extras_dir()
    if target is None:
        return []
    platforms = _pip_platforms(sysconfig.get_platform().replace("-", "_").replace(".", "_"))
    return [
        "--target", str(target),
        "--upgrade",
        "--only-binary=:all:",
        "--implementation", "cp",
        "--python-version", f"{sys.version_info.major}.{sys.version_info.minor}",
        *(arg for platform in platforms for arg in ("--platform", platform)),
    ]


def _pip_platforms(platform: str, glibc: str | None = None) -> list[str]:
    """The wheel platform tags this interpreter runs, for pip's `--platform`.

    **On Linux the interpreter's own tag matches no wheel anyone publishes.**
    `sysconfig` says `linux_x86_64`, and PyPI's compiled wheels are tagged
    `manylinux_2_17_x86_64` and the like, which pip does not derive from it
    when `--platform` is given. So on the packaged Linux app every extra
    with a compiled wheel failed to resolve: `--install-extras docx` ended
    in "ResolutionImpossible" because no lxml wheel matched (measured on a
    Linux build). Windows (`win_amd64`) and macOS tags are used as they are.
    The manylinux tags run from this machine's glibc down to 2.17, the
    oldest any current wheel targets, plus their legacy aliases.
    """
    if not platform.startswith("linux_"):
        return [platform]
    arch = platform[len("linux_"):]
    if glibc is None:
        import platform as _platform

        libc, glibc = _platform.libc_ver()
        if libc != "glibc":
            return [platform]
    try:
        major, minor = (int(part) for part in glibc.split(".")[:2])
    except ValueError:
        return [platform]
    tags = [f"manylinux_{major}_{m}_{arch}" for m in range(minor, 16, -1)] if major == 2 else []
    if major == 2 and minor >= 17:
        tags.append(f"manylinux2014_{arch}")
    if major == 2 and minor >= 12:
        tags.append(f"manylinux2010_{arch}")
    if major == 2 and minor >= 5:
        tags.append(f"manylinux1_{arch}")
    return [*tags, platform]


def _pip_base_command() -> list[str] | None:
    """`[python, "-m", "pip"]`, or `None` if `find_system_python` found no
    real interpreter to run it with."""
    python = find_system_python()
    return [python, "-m", "pip"] if python else None


#: Shown when `_pip_base_command()` returns `None`, frozen, and no system
#: Python found. Names the actual fix (not just "something went wrong"),
#: since "install Python" is not the answer most error messages in this
#: no-terminal-required app would ever need to give.
NO_PYTHON_FOUND_MESSAGE = (
    "No Python found on this computer, and the packaged app needs one to "
    "download a package. Install Python from python.org (any recent version, "
    "the default options are fine), then try again."
)


#: The two rows the captions helper reads; changing either stops the helper
#: first (`_release_captions_helper`).
CAPTIONS_IDS = ("captions", "captionmodel")
_CAPTIONS_NO_BUILD = (
    "No whisper.cpp build for this computer yet. Captions use the Voice notes "
    "engine when it is installed."
)
#: The sentence for an `Extra.platforms` miss, by extra id.
_VOICE_NO_BUILD = "No Piper build for this computer yet. Your browser's own voices keep reading aloud."
NO_BUILD_REASON = {
    "captions": _CAPTIONS_NO_BUILD,
    "captionmodel": _CAPTIONS_NO_BUILD,
    "naturalvoice": _VOICE_NO_BUILD,
    "naturalvoice-voice": _VOICE_NO_BUILD,
}


def _extra_size(extra_id: str) -> str:
    found = next((extra for extra in EXTRAS if extra.id == extra_id), None)
    return (found.size or "").lstrip("~") if found else ""


#: The OCR workspace's offer says each install's size from this table
#: (`ocr.engine_state`); ocr.py cannot import this module (the cycle lint).
ocr.extra_size = _extra_size

def download_mb(extra: "Extra") -> int:
    """The `size` text ("~2 GB: ...", "~16 MB") as megabytes, for one sentence
    that says how much a first setup downloads; 0 when it cannot be read."""
    found = re.match(r"~?\s*([\d.]+)\s*(GB|MB)", extra.size)
    if not found:
        return 0
    value = float(found.group(1)) * (1000 if found.group(2) == "GB" else 1)
    return int(round(value))


EXTRAS_BY_ID = {extra.id: extra for extra in EXTRAS}


@dataclass(frozen=True)
class Bundle:
    """A named group of extras that one kind of work needs together.

    INBOX 595, the owner: "should we bundle multiple packages together for
    bulk download if various features need multiple libraries". A bundle is
    only a list of ids from the allowlist above, so it can never name a
    package the allowlist does not: installing one is installing each of its
    entries in turn, with each entry's own guards (`start_bulk`).
    """

    id: str
    label: str
    #: One sentence, said under the bundle's name.
    about: str
    extras: tuple[str, ...]


#: Defined once, here; `GET /extras` carries them and the Packages screen
#: draws them. An entry may be in more than one (pdfpages reads scans for
#: both Documents and Vision), and every entry is in at least one
#: (`tests/test_extras_bundles.py`), so nothing is reachable only by hand.
BUNDLES: tuple[Bundle, ...] = (
    Bundle(
        id="documents",
        label="Documents",
        about="Import PDFs, Word files and slides, and read scanned PDFs.",
        extras=("documents", "pdfpages"),
    ),
    Bundle(
        id="vision",
        label="Vision",
        about="Read the text in pictures and in scanned pages.",
        extras=("rapidocr", "pdfpages"),
    ),
    Bundle(
        id="reading-languages",
        label="More reading languages",
        about=f"Read {', '.join(pack.name for pack in ocr_packs.PACKS)} in pictures.",
        extras=("rapidocr", *(pack.id for pack in ocr_packs.PACKS)),
    ),
    Bundle(
        id="tesseract",
        label="Tesseract",
        about="A second reader of pictures, for people who already use it.",
        extras=("ocr",),
    ),
    Bundle(
        id="ai",
        label="AI",
        about="Search by meaning, and tool calling and models without a separate runner.",
        extras=("semantic", "needle", "localllm"),
    ),
    Bundle(
        id="voice",
        label="Voice",
        about="Dictate notes and questions, transcribed on this computer.",
        extras=("voice",),
    ),
    Bundle(
        id="speakers",
        label="Speakers",
        about="Label who speaks in a transcript by their voice, on this computer.",
        extras=("speakers", "speakermodels"),
    ),
    Bundle(
        id="captions",
        label="Live captions",
        about="Captions over any screen as you speak, written on this computer.",
        extras=("captions", "captionmodel"),
    ),
    Bundle(
        id="naturalvoice",
        label="Natural voice",
        about="Read aloud and audio overviews in a natural voice, made on this computer.",
        extras=("naturalvoice", "naturalvoice-voice"),
    ),
    Bundle(
        id="vad",
        label="Speech detection",
        about="Find where speech is in a recording, on this computer.",
        extras=("vad", "vad-model"),
    ),
    Bundle(
        id="desktop",
        label="Desktop",
        about="Tessellate in its own window, with a tray icon on Windows.",
        extras=("desktop",),
    ),
    Bundle(
        id="languages",
        label="Languages",
        about="Translate a passage into Spanish, check grammar a second way, and spell-check French, German and Spanish, on this computer.",
        extras=("translate", "languagetool", "spell-fr", "spell-de", "spell-es"),
    ),
    Bundle(
        id="translate-languages",
        label="More translation languages",
        about="French, German, Italian and Portuguese with English, and Spanish back to English, for Translate this.",
        extras=("translate", *(f"translate-{lang}" for lang, _n, _p in _TRANSLATE_LANGUAGES)),
    ),
    Bundle(
        id="code",
        label="Code",
        about="Run Python files inside the app, and lint them, offline.",
        extras=("pyodide", "ruff"),
    ),
    Bundle(
        id="webreads",
        label="Web reads",
        about="Open sites that refuse the plain reader by presenting a browser's handshake, when you turn it on.",
        extras=("browserreads",),
    ),
)

BUNDLES_BY_ID = {bundle.id: bundle for bundle in BUNDLES}


@dataclass
class InstallState:
    """What one install is doing, for `/tasks` and the panel."""

    running: bool = False
    extra_id: str = ""
    step: str = ""
    #: How far a download has got, 0 to 1 over all its files, or None while
    #: nothing can say (pip reports no fraction worth believing). Set by
    #: `extra_downloads._fetch`; read by `/extras` and `/tasks` so the
    #: installer shows a real bar, not a spinner, when there is one.
    fraction: float | None = None
    log: list[str] = field(default_factory=list)
    started: float = 0.0
    outcome: str = ""  # "" while running, then completed | failed
    #: The live pip process, so `cancel()` below can actually stop it. Asked
    #: for directly: "allow the quitting/killing of background tasks as well".
    #: pip has no cooperative stop, it is a subprocess spending minutes
    #: building a wheel: so the only honest way to quit one is to terminate
    #: it, which is what a user pressing Quit is asking for. Kept off the wire:
    #: `status()` and `/tasks` build their own dicts and never touch this.
    process: object | None = None
    #: True once someone asked for it to stop, so the failure that follows is
    #: reported as a cancellation rather than as pip having gone wrong.
    cancelled: bool = False
    #: True when the app began this install itself (search by meaning found
    #: its package missing) rather than a person pressing Install, so the
    #: interface can say so and offer "Don't install" (routes_tasks, `auto`).
    auto: bool = False
    landed: Callable[[], None] | None = None  # see `start`


#: One at a time, process-wide. Two pips against one environment is a way to
#: corrupt it, and there is no reason to want it.
_state = InstallState()
_lock = threading.Lock()

#: Bounded, like the SearXNG installer's log: this is a progress indicator, not
#: a build record, and pip on a large wheel prints a great deal.
MAX_LOG_LINES = 200

#: What a bulk action can do. Reinstall is pip's `--force-reinstall` through
#: the same runner as a single Reinstall (`_run_install`), not an uninstall
#: and an install: one pip call that replaces the files in place leaves the
#: package usable if it is stopped half way, where a removal followed by a
#: failed download leaves nothing.
BULK_ACTIONS = ("install", "uninstall", "reinstall")
_BULK_VERBS = {
    "install": ("Installing", "Installed"),
    "uninstall": ("Removing", "Removed"),
    "reinstall": ("Reinstalling", "Reinstalled"),
}


@dataclass
class BulkState:
    """A bulk action: several extras, one after another, as one pool job.

    `_state` above still describes the package in hand, so `/tasks`, the log
    and Quit work on a bulk exactly as on a single install; this adds the
    list, each entry's outcome and sentence, and whether the rest should run.
    """

    running: bool = False
    action: str = ""
    bundle: str = ""
    #: `{"id", "label", "outcome", "message"}` per extra, in the order asked.
    #: outcome: queued, running, completed, failed, skipped or cancelled.
    items: list[dict] = field(default_factory=list)
    started: float = 0.0
    #: Set by `cancel()`: the package in hand stops and the rest never start.
    cancelled: bool = False
    #: When it is over: completed, failed (one or more did) or cancelled.
    outcome: str = ""
    message: str = ""


_bulk = BulkState()

#: A person's installs asked for while the installer was busy, in order (`_next_queued`): the second was forgotten.
_queue: list[tuple[Extra, bool]] = []

#: An installed extra's version and its own files' size, by id. Reading
#: package metadata walks `sys.path`, and the Packages screen polls while
#: anything runs, so it is read once and forgotten whenever an install or a
#: removal ends (`_forget_footprints`).
_footprints: dict[str, tuple[str, int | None]] = {}
_footprint_lock = threading.RLock()


def is_installed(extra: Extra) -> bool:
    """Can this interpreter import it *right now*?

    `find_spec` rather than a real import: importing torch to answer a status
    question would cost seconds and a great deal of memory on a screen the user
    is only looking at.

    A download extra has no module: it is installed when its folder holds
    the pinned version (`extra_downloads.is_installed`), a disk look.
    """
    if bundled.extra_bundled(extra.id):
        return not bundled.switched_off(extra.id)
    if extra.kind == "download":
        return extra_downloads.is_installed(extra)
    try:
        found = importlib.util.find_spec(extra.module) is not None
    except (ImportError, ValueError):
        # A half-installed package can raise here rather than returning None.
        # "Not usable" is the honest answer either way.
        return False
    #: **OCR is two halves, and the row said "Installed" for one** (INBOX 443
    #: (3)). `pytesseract` importing proves the Python wrapper, not the
    #: `tesseract` program, so the Packages row showed a green tick on a
    #: machine whose Library reads nothing. Installed means it can read, which
    #: is also what lets the Install button run again to fetch the program.
    if extra.id == "ocr":
        return found and ocr.tesseract_available()
    return found


def _waiting(extra_id: str) -> bool:
    """Waiting its turn, on its own or in a bulk action."""
    return any(extra.id == extra_id for extra, _ in _queue) or (
        _bulk.running and any(item["id"] == extra_id and item["outcome"] == "queued" for item in _bulk.items)
    )


def queued() -> bool:
    return bool(_queue)


def status(sizes: bool = True) -> list[dict]:
    """Every extra, with whether it is installed and whether it is installing,
    and once installed its version and the size of its own files. A screen that
    only asks "is it here" passes `sizes=False`: just after launch the walk
    behind them is still running, and the answer waited 3.1 s for it."""
    rows = []
    for extra in EXTRAS:
        row = _status_row(extra)
        found = (footprint(extra) if sizes else _footprints.get(extra.id)) if row["installed"] else None
        row["version"], row["disk_bytes"] = found or ("", None)
        row["bundles"] = [bundle.id for bundle in BUNDLES if extra.id in bundle.extras]
        #: Waiting its turn in a bulk action, so the row can say so rather
        #: than offering an Install that would be refused.
        row["queued"] = _waiting(extra.id)
        rows.append(row)
    return rows


def _status_row(extra: Extra) -> dict:
    installed, locked = is_installed(extra), removal_locked(extra)
    return {
        "id": extra.id,
        "label": extra.label,
        "enables": extra.enables,
        "size": extra.size,
        #: The OCR caveat explains how the program gets installed; once it
        #: can read, it is noise under a green "Installed".
        "caveat": "" if extra.id == "ocr" and installed else extra.caveat,
        "unavailable": unavailable_reason(extra),
        #: No build for this computer, which waiting will not change (the
        #: chip says "Not for this computer", not "Not ready yet").
        "no_build": _no_build(extra),
        #: Whether Settings may offer Remove: a packaged build is its own
        #: desktop window, so that one is kept (INBOX 904 B27).
        "removable": not locked,
        "locked": locked,
        "packages": list(extra.packages),
        "kind": extra.kind,
        "licence": extra.licence,
        #: Where a download comes from, for the confirm dialog ("pypi.org"
        #: for pip, which is what pip reaches by default).
        "source": extra_downloads.source(extra) if extra.kind == "download" else "pypi.org",
        "installed": installed,
        "installing": _state.running and _state.extra_id == extra.id,
        "step": _state.step if _state.running and _state.extra_id == extra.id else "",
        "fraction": _state.fraction if _state.running and _state.extra_id == extra.id else None,
        **bundled_extras.facts(extra, frozen_extras_dir()),
    }


def bundles() -> list[dict]:
    """The bundles, for `GET /extras`."""
    return [
        {"id": bundle.id, "label": bundle.label, "about": bundle.about, "extras": list(bundle.extras)}
        for bundle in BUNDLES
    ]


def footprint(extra: Extra) -> tuple[str, int | None]:
    """(version, bytes on disk) of an installed extra, or ("", None).

    A pip extra is read from its packages' own metadata: the version of the
    first package it names (the one the label is about), and the size its RECORD files list for every package it
    names, never their dependencies, the same line `_run_uninstall` draws: fastembed is a few hundred kilobytes, and
    the ONNX Runtime it pulled in belongs to whoever else uses it.
    A packaged build reads its own folder (`frozen_extras_dir`). A download
    extra is its pinned version and its folder.
    """
    if extra.id in _footprints:
        return _footprints[extra.id]
    #: One walk, whoever asks: the first request after launch used to walk the same files as the warm-up beside it.
    with _footprint_lock:
        if extra.id not in _footprints:
            try:
                _footprints[extra.id] = _read_footprint(extra)
            except Exception:  # noqa: BLE001  # a status row must never fail on odd metadata
                _logger.debug("couldn't read the footprint of %s", extra.id, exc_info=True)
                _footprints[extra.id] = ("", None)
        return _footprints[extra.id]


def _found_distributions(wanted: list[str], target) -> dict:  # noqa: ANN001
    """The wanted distributions that are installed: in the frozen extras
    folder when there is one, else in the running environment."""
    from importlib import metadata

    found: dict[str, metadata.Distribution] = {}
    if target is not None:
        for dist in metadata.distributions(path=[str(target)]):
            name = _canonical(str(dist.metadata.get("Name") or ""))
            if name in wanted:
                found.setdefault(name, dist)
    else:
        for name in wanted:
            try:
                found[name] = metadata.distribution(name)
            except metadata.PackageNotFoundError:
                continue
    return found


def _read_footprint(extra: Extra) -> tuple[str, int | None]:
    if bundled.extra_bundled(extra.id):
        return bundled_extras.footprint(extra)
    if extra.kind == "download":
        folder = extra_downloads.folder(extra)
        if not folder.is_dir():
            return "", None
        total = sum(path.stat().st_size for path in folder.rglob("*") if path.is_file())
        return extra_downloads.version_here(extra), total
    target = frozen_extras_dir()
    wanted = [_canonical(_requirement_name(package)) for package in extra.packages]
    found = _found_distributions(wanted, target)
    if not found:
        return "", None
    first = found.get(wanted[0]) or next(iter(found.values()))
    total = sum(entry.size or 0 for dist in found.values() for entry in (dist.files or []))
    return str(first.version or ""), total or None


def installed_bytes() -> int:
    """What the installed extras weigh together, from their own files only (the same line `footprint` draws), for the
    storage breakdown. Reads the cache the Packages screen fills: one metadata walk the first time, nothing after."""
    total = 0
    for extra in EXTRAS:
        try:
            if is_installed(extra) and not bundled.extra_bundled(extra.id):
                total += footprint(extra)[1] or 0
        except Exception:  # noqa: BLE001  # a number for a bar must never fail the page
            _logger.debug("couldn't weigh %s", extra.id, exc_info=True)
    return total


def warm_footprints() -> None:
    """Read every installed extra's version and size once, off any request
    (L-general-566: the first `GET /extras` walked every installed package's
    files, 5,058 ms on the owner's machine, the first open of Settings). Run
    at launch on a thread; an extra that fails to read is left for the request."""
    for extra in EXTRAS:
        try:
            if is_installed(extra):
                footprint(extra)
        except Exception:  # noqa: BLE001  # a warm-up must never stop the launch
            _logger.debug("couldn't warm the footprint of %s", extra.id, exc_info=True)


def _forget_footprints() -> None:
    _footprints.clear()


def bulk_status() -> dict:
    """The bulk action in hand or the last one, for `GET /extras`."""
    done = sum(1 for item in _bulk.items if item["outcome"] not in ("queued", "running"))
    return {
        "running": _bulk.running,
        "action": _bulk.action,
        "bundle": _bulk.bundle,
        "items": [dict(item) for item in _bulk.items],
        "done": done,
        "total": len(_bulk.items),
        "outcome": _bulk.outcome,
        "message": _bulk.message,
    }


def bulk() -> BulkState:
    return _bulk


def removal_locked(extra: Extra) -> str:
    """Why this extra cannot be removed here, or "".

    The packaged app (`sys.frozen`) is its own desktop window: "I shouldn't be
    able to uninstall the desktop view in the packaged windows app" (INBOX 904
    B27). Removing pywebview there leaves an app with no way to open. A source
    install runs in a browser tab and may take it out.
    """
    if extra.id == "desktop" and getattr(sys, "frozen", False):
        return "The desktop window is how the packaged app opens, so it stays. Reinstall it if it misbehaves."
    return bundled_extras.removal_refusal(extra, frozen_extras_dir())


def _no_build(extra: Extra) -> bool:
    return bool(extra.platforms) and extra_downloads.platform_key() not in extra.platforms


def unavailable_reason(extra: Extra) -> str:
    """Why this cannot be installed here, or "": the entry's own reason, or
    for a download extra with per-platform files, none built for this
    computer (`extra_downloads.platform_reason`)."""
    if extra.unavailable:
        return extra.unavailable
    if _no_build(extra):
        return NO_BUILD_REASON.get(extra.id, "There is no build of this for your computer yet.")
    if extra.id == "languagetool":
        from tessellate.core import languagetool_files

        return languagetool_files.java_reason()
    if extra.kind == "download":
        return extra_downloads.platform_reason(extra)
    return ""


def current() -> InstallState:
    return _state


def cancel(_name: str = "") -> tuple[bool, str]:
    """Stop the running pip, if there is one. Returns (stopped, message).

    **Terminate, not a flag.** Everything else in this app that can be quit
    checks a cooperative `cancel_requested` between steps, because everything
    else is a loop this app wrote. pip is not: it is a child process that may
    be five minutes into compiling a wheel and will not look at anything we
    set. `terminate()` is the only stop that stops it, and it is what someone
    who pressed Quit meant.

    Not left half-installed: pip writes each package through a staging
    directory, but a requirement's dependencies land one by one, so
    `_run_install` rolls back whatever is new once pip has exited
    (`_roll_back`) and removes pip's temporary folder. The extras panel
    re-reads `is_installed` on its next poll and says "not installed".
    """
    #: What waited is dropped with what is in hand: Quit means stop installing.
    _queue.clear()
    if _bulk.running:
        #: A bulk action stops whole: the package in hand the way a single
        #: one stops (below), and none of the rest starts (`_run_bulk`).
        #: Between two packages nothing is running yet, and the flag alone
        #: is the stop.
        _bulk.cancelled = True
        if not _state.running:
            return True, "Stopping before the next package."
    process = _state.process
    extra = EXTRAS_BY_ID.get(_state.extra_id)
    if _state.running and extra is not None and extra.kind == "download":
        # A download is this app's own loop, so it is stopped the cooperative
        # way: `extra_downloads._fetch` checks the flag between chunks, and the
        # staging folder goes with it.
        _state.cancelled = True
        _state.step = "Stopping…"
        return True, "Stopping the download."
    if _state.running and process is None:
        #: Pip is not launched yet (the command is being built): the flag alone
        #: is the stop, and `_run_install` ends pip the moment it starts. The
        #: notice's Undo is pressable in this window.
        _state.cancelled = True
        _state.step = "Stopping…"
        return True, "Stopping the install."
    if not _state.running or process is None:
        if _bulk.running:
            return True, "Stopping before the next package."
        return False, "Nothing is installing."
    _state.cancelled = True
    _state.step = "Stopping…"
    try:
        process.terminate()
    except Exception as exc:  # noqa: BLE001  # an already-dead child is a win
        _logger.debug("couldn't terminate pip: %s", exc)
    return True, "Stopping the install."


def _requirement_name(spec: str) -> str:
    """`markitdown[pdf,docx]>=0.1` -> `markitdown`: the project a requirement
    names, which is what an uninstall takes."""
    return re.split(r"[\[<>=!~;\s]", spec, maxsplit=1)[0]


def _canonical(name: str) -> str:
    """PEP 503's normal form, so `python-docx` finds `python_docx`."""
    return re.sub(r"[-_.]+", "-", name).lower()


def _remove_from_frozen_target(extra: Extra, target: Path) -> None:
    """Remove an extra from a packaged build's own folder, without pip.

    **Why not pip.** `pip uninstall` has no `--target`: it removes from the site-packages of the Python running
    it, on the packaged app the borrowed system Python (`find_system_python`), which does not have the extra
    (`_frozen_target_args` put it in the data folder). So it warned, exited 0, and the card said "removed" over a
    package that still imported; or removed someone's own copy. The folder's own metadata says what each wheel
    put there (its RECORD), so this deletes that list and nothing else, and needs no Python at all.

    Only files inside `target` are touched, whatever a RECORD says, and only the projects the entry names, never
    their dependencies: the same rule `_run_uninstall` states for pip.
    """
    from importlib import metadata

    root = target.resolve()
    wanted = {_canonical(_requirement_name(package)) for package in extra.packages}
    removed: list[str] = []
    stuck: list[str] = []
    touched_dirs: set[Path] = set()
    for dist in metadata.distributions(path=[str(root)]):
        name = str(dist.metadata.get("Name") or "")
        if _canonical(name) not in wanted:
            continue
        _state.step = f"Removing {name}"
        _delete_dist_files(dist, root, stuck, touched_dirs)
        removed.append(name)
    _prune_empty_folders(touched_dirs, root)
    _state.outcome = "failed" if stuck else "completed"
    _state.log.extend(f"Removed {name}" for name in removed)
    if stuck:
        _state.log.extend(f"In use: {path}" for path in stuck[:20])
        _state.step = (
            f"Some of {extra.label} is still in use. Restart Tessellate and "
            "remove it again: Windows keeps files that are open."
        )
    else:
        _state.step = f"{extra.label} removed: restart Tessellate to free it." if removed else f"{extra.label} was not installed, so there was nothing to remove."


def _delete_dist_files(dist, root: Path, stuck: list[str], touched_dirs: set[Path]) -> None:  # noqa: ANN001
    """Unlink what one wheel's RECORD lists (inside `root` only), then its `.dist-info` folder."""
    for entry in dist.files or []:
        path = Path(str(dist.locate_file(entry))).resolve()
        if root not in path.parents or not path.is_file():
            continue
        try:
            path.unlink()
            touched_dirs.add(path.parent)
        except OSError:
            stuck.append(str(path.relative_to(root)))
    info_dir = getattr(dist, "_path", None)
    if info_dir is not None and root in Path(info_dir).resolve().parents:
        shutil.rmtree(info_dir, ignore_errors=True)


def _prune_empty_folders(touched_dirs: set[Path], root: Path) -> None:
    # A folder is left holding the `__pycache__` Python wrote after the install, which no RECORD lists.
    for folder in sorted(touched_dirs, key=lambda p: len(p.parts), reverse=True):
        while folder != root and root in folder.parents and folder.is_dir():
            if [child for child in folder.iterdir() if child.name != "__pycache__"]:
                break
            shutil.rmtree(folder, ignore_errors=True)
            folder = folder.parent


def _shared_with_others(names: list[str], leaving: set[str]) -> set[str]:
    """Which of `names` another installed project needs (canonical names).

    `pdfpages` lists Pillow, and in a source install Pillow is also fastembed's
    and RapidOCR's own requirement: Undo on the notice removed it from under
    them (L667, a real install and Undo in a scratch venv). Optional-extra
    requirements (`; extra == ...`) do not count as needing it."""
    from importlib import metadata

    wanted = {_canonical(name) for name in names}
    shared: set[str] = set()
    for dist in metadata.distributions():
        if _canonical(str(dist.metadata.get("Name") or "")) in leaving:
            continue
        for requirement in dist.requires or []:
            head, _, marker = requirement.partition(";")
            if "extra ==" in marker:
                continue
            if _canonical(_requirement_name(head.strip())) in wanted:
                shared.add(_canonical(_requirement_name(head.strip())))
    return shared


def _removable_names(extra: Extra) -> list[str]:
    """The entry's packages pip may remove: not those another project needs (logged)."""
    names = [_requirement_name(package) for package in extra.packages]
    shared = _shared_with_others(names, {_canonical(name) for name in names})
    for name in names:
        if _canonical(name) in shared:
            _state.log.append(f"Kept {name}: another package needs it.")
    return [name for name in names if _canonical(name) not in shared]


def _run_uninstall(extra: Extra) -> None:
    """pip uninstall, with the same bookkeeping the install has.

    Only the packages this entry named, never their dependencies: removing
    `fastembed` leaves ONNX Runtime behind, which is right, it is 70 MB
    that something else may be using, and a button labelled "uninstall one
    thing" must not quietly take five.
    """
    try:
        target = frozen_extras_dir()
        if target is not None:
            _remove_from_frozen_target(extra, target)
            return
        pip_base = _pip_base_command()
        if pip_base is None:
            _state.outcome = "failed"
            _state.step = NO_PYTHON_FOUND_MESSAGE
            return
        names = _removable_names(extra)
        if not names:
            _state.outcome = "completed"
            _state.step = f"{extra.label} removed: what it added is shared, so it stays."
            return
        command = [*pip_base, "uninstall", "-y", "--disable-pip-version-check", *names]
        _state.step = f"pip uninstall {' '.join(extra.packages)}"
        process = subprocess.Popen(  # noqa: S603  # fixed args from the allowlist, no shell
            command,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            bufsize=1,
            creationflags=NO_WINDOW,
        )
        _state.process = process
        for line in process.stdout or []:
            line = line.rstrip()
            if not line:
                continue
            _state.log.append(line)
            del _state.log[:-MAX_LOG_LINES]
            _state.step = line[:120]
        code = process.wait()
        _state.outcome = "completed" if code == 0 else "failed"
        _state.step = (
            f"{extra.label} removed: restart Tessellate to free it."
            if code == 0
            else _pip_reason(_state.log, f"pip exited with code {code}")
        )
    except (OSError, subprocess.SubprocessError):
        # The exception text can carry a filesystem path or other local detail,
        # and `_state.step` goes straight to the browser via `/extras` and
        # `/tasks`. Flagged by CodeQL as `py/stack-trace-exposure`, same shape
        # as `embedmodels.remove`. Full detail goes to the log, which only the
        # owner of the machine reads; the caller gets the fact, not the internals.
        _logger.exception("Couldn't run pip to remove %s", extra.label)
        _state.outcome = "failed"
        _state.step = "Couldn't run pip: see Settings, Logs for why."
    finally:
        #: Down with the process, as the installs do: a removal left it up, and
        #: every install after it was refused as "already running".
        _state.running = False
        _state.process = None
        if _state.cancelled:
            # Terminating pip mid-download makes it exit non-zero, which the
            # branches above have already written up as a failure. It wasn't
            # one, someone pressed Quit, and a task history full of
            # "Installing X failed" for things nobody wanted is how a history
            # stops being read.
            _state.outcome = "cancelled"
            _state.step = "Stopped before it finished."
        if _state.outcome == "failed":
            _logger.error(
                "Removing %s failed: %s\n%s",
                extra.label,
                _state.step,
                "\n".join(_state.log[-40:]),
            )
        else:
            _logger.info("Removed %s.", extra.label)


#: Matches an extras marker in a requirement line, e.g. the `[standard]` in
#: `uvicorn[standard]>=0.52.1,<1.0`. pip's `-c` constraints flag rejects
#: extras outright, "ERROR: Constraints cannot have extras", and that
#: failure is for the *whole constraints file*, not just the offending line,
#: which is why every extras install failed the same way `requirements.txt`
#: itself has two: `uvicorn[standard]`, `fsspec[http]`.
_REQUIREMENT_EXTRAS_RE = re.compile(r"\[[^\]]*\]")


def _bundle_root() -> Path:
    """The repo root from source, the packaged app's bundle root when frozen (see `_requirements_path`)."""
    if getattr(sys, "frozen", False):
        return Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent))
    return Path(__file__).resolve().parents[3]


def _requirements_path() -> Path:
    """`requirements.txt`, from a checkout or from the packaged app's bundle.

    `parents[3]` of this file is the repo root from source; in a PyInstaller
    build it is the folder *above* the bundle, where there is no such file,
    so every extra a packaged app installed went in unconstrained, free to
    pull a numpy or a tokenizers the rest of the app was never built against.
    Both specs bundle the file at the root, beside alembic.ini.
    """
    return _bundle_root() / "requirements.txt"


#: Each pip extra's version bounds (L-world-class-320, SECURITY.md T23):
#: an install used to take whatever PyPI's newest release was that day.
#: The floor is the release current on 2026-11-21 (read from PyPI), the cap
#: the next major, or the next minor for a 0.x project, as requirements.txt
#: caps its own; fastembed's bound is requirements.txt's. A constraint, not
#: a requirement, so it bounds the package wherever it is pulled in and the
#: extra's `packages` stay names. The hashed locks (L-world-class-691,
#: requirements/extras, scripts/lock_extras.py) are resolved against them.
EXTRA_BOUNDS = (
    "pypdfium2>=5.15,<6",
    "Pillow>=13.0,<14",
    "onnxruntime>=1.32,<2",
    "faster-whisper>=1.2,<2",
    "pywebview>=6.2,<7",
    "pystray>=0.19.5,<0.20",
    "markitdown>=0.1.9,<0.2",
    "pytesseract>=0.3.13,<0.4",
    "rapidocr>=3.10,<4",
    "opencv-python-headless>=5.1,<6",
    "llama-cpp-python>=0.3.37,<0.4",
    "sherpa-onnx>=2.0,<3",
    "sentence-transformers>=6.3,<7",
    "torch>=2.15,<3",
    "curl_cffi>=0.17,<0.18",
)


def _lock_path(extra: Extra) -> Path:
    """The hashed lock `scripts/lock_extras.py` wrote for this extra (L-world-class-691), beside
    requirements.txt in a checkout and in the packaged bundle."""
    return _bundle_root() / "requirements" / "extras" / f"{extra.id}.txt"


def _constraints_copy(req_path: Path) -> Path | None:
    """A version of `req_path` pip will actually accept as a `-c` file, with
    `EXTRA_BOUNDS` after it (alone when the file cannot be read).

    A constraint only needs the version bound, not the extra, so this strips
    `[...]` rather than dropping the affected lines, `uvicorn` and `fsspec`
    still get pinned, just without the part `-c` can't parse. Written to a
    temp file; the caller deletes it once pip has run.
    """
    try:
        text = _REQUIREMENT_EXTRAS_RE.sub("", req_path.read_text(encoding="utf-8"))
    except OSError:
        text = ""
    fd, tmp_path = tempfile.mkstemp(prefix="memorymap-pip-constraints-", suffix=".txt")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(text.rstrip("\n") + "\n\n# Optional extras (core/extras.py EXTRA_BOUNDS)\n" + "\n".join(EXTRA_BOUNDS) + "\n")
    return Path(tmp_path)


def _installed_snapshot() -> set[str]:
    """What is installed before pip starts: the packaged build's extras
    folder entries, or the running environment's distribution names."""
    target = frozen_extras_dir()
    if target is not None:
        return {child.name for child in target.iterdir()} if target.is_dir() else set()
    from importlib import metadata

    return {_canonical(str(d.metadata.get("Name") or "")) for d in metadata.distributions()}


def _roll_back(before: set[str]) -> None:
    """Take out what a stopped install put in (the owner: "make sure the
    cancelled install doesnt leave it half installed and taking up space").
    pip installs a requirement's dependencies one at a time, so a Stop after
    torch landed left torch. Only what was not there before goes; anything
    the person already had stays, even if a reinstall touched it."""
    target = frozen_extras_dir()
    if target is not None:
        root = target.resolve()
        for child in list(target.iterdir()) if target.is_dir() else []:
            if child.name in before or root not in child.resolve().parents:
                continue
            if child.is_dir():
                shutil.rmtree(child, ignore_errors=True)
            else:
                child.unlink(missing_ok=True)
        _state.log.append("Removed what it had installed so far.")
        return
    new = sorted(_installed_snapshot() - before)
    pip_base = _pip_base_command()
    if not new or pip_base is None:
        return
    try:
        subprocess.run(  # noqa: S603  # names pip itself reported installed, no shell
            [*pip_base, "uninstall", "--yes", "--disable-pip-version-check", *new],
            capture_output=True, timeout=600, check=False, creationflags=NO_WINDOW,
        )
        _state.log.append(f"Removed what it had installed so far: {', '.join(new)}.")
    except (OSError, subprocess.SubprocessError):
        _logger.warning("Couldn't remove a stopped install's packages", exc_info=True)


def _install_ocr_binary(extra: Extra) -> None:
    # The one extra with a system-binary half pip can't touch: 
    # asked for directly ("automate it if possible"). Best-effort:
    # a failed *binary* install never flips this extra's own
    # outcome to "failed", the pip packages are genuinely
    # installed and useful (ocr.py degrades cleanly without the
    # binary), so the honest outcome is still "completed", just
    # with the binary attempt's own result folded into the message.
    _state.step = "Installing the Tesseract program…"
    #: The wrapper was installed by a child process a moment ago; the
    #: import system caches directory listings, so without this the
    #: next `find_spec` can still say it is missing.
    importlib.invalidate_caches()
    installed, binary_message = ocr.attempt_binary_install()
    ocr.clear_language_cache()
    _state.log.append(binary_message)
    #: Said as it is (INBOX 443 (3)): this used to say "installed:
    #: restart Tessellate to use it" even when the program was missing
    #: and a restart would change nothing. The reader imports lazily,
    #: so a ready engine needs no restart.
    _state.step = (
        f"{extra.label} is ready. {binary_message}"
        if installed
        else f"The Python part is installed, but the Tesseract program is not. {binary_message}"
    )


def _install_cleanup(extra: Extra, pip_tmp: Path, before, constraints_copy: Path | None) -> None:  # noqa: ANN001
    #: `running` stays true until `_run_install`'s finally: a client that waits for
    #: idle (the notice's Undo) must not see a stopped install's files before the
    #: roll-back has taken them out.
    _state.process = None
    if _state.cancelled:
        # Terminating pip mid-download makes it exit non-zero, which the
        # branches above have already written up as a failure. It wasn't
        # one, someone pressed Quit, and a task history full of
        # "Installing X failed" for things nobody wanted is how a history
        # stops being read.
        _state.outcome = "cancelled"
        _state.step = "Stopped before it finished."
        _roll_back(before)
        importlib.invalidate_caches()
    shutil.rmtree(pip_tmp, ignore_errors=True)
    # See the module docstring's numbered note above `_logger`: this call
    # was missing entirely until now, which is the actual reason a failed
    # *install* never reached Settings, Logs, `_run_uninstall` had it,
    # this function did not.
    if _state.outcome == "failed":
        _logger.error(
            "Installing %s failed: %s\n%s",
            extra.label,
            _state.step,
            "\n".join(_state.log[-40:]),
        )
    else:
        _logger.info("Installed %s.", extra.label)
    from tessellate.core import taskhistory
    taskhistory.record(
        "extra",
        f"Installing {extra.label}",
        _state.outcome,
        _state.step,
        duration_ms=(time.time() - _state.started) * 1000 if _state.started else None,
    )
    if constraints_copy is not None:
        constraints_copy.unlink(missing_ok=True)


def _run_install(extra: Extra, reinstall: bool = False) -> None:
    """pip, in a worker thread, with its output kept for the panel."""
    constraints_copy: Path | None = None
    #: pip's own temporary folder, removed whatever happens: a terminated pip
    #: leaves its unpacked wheels (gigabytes for torch) in the system temp.
    pip_tmp = Path(tempfile.mkdtemp(prefix="memorymap-pip-"))
    before = _installed_snapshot()
    try:
        # `sys.executable -m pip` and never a bare `pip`, see
        # `_pip_base_command`'s own docstring for why that's not quite right
        # either once the app is a frozen build, and what this does instead.
        pip_base = _pip_base_command()
        if pip_base is None:
            _state.outcome = "failed"
            _state.step = NO_PYTHON_FOUND_MESSAGE
            return
        # Constrain every extra install against requirements.txt so an optional
        # package's own dependency resolution can't drag a base package (e.g.
        # tokenizers, numpy) to a version the rest of the app doesn't expect.
        req_path = _requirements_path()
        constraints_copy = _constraints_copy(req_path)
        constraint = ["-c", str(constraints_copy)] if constraints_copy else []
        lock = _lock_path(extra)
        if not lock.is_file():
            _state.outcome = "failed"
            _state.step = f"The install list for {extra.label} is missing from this build, so nothing was installed."
            return

        command = [
            *pip_base,
            "install",
            "--disable-pip-version-check",
            # A reinstall is for the case the button exists to serve: it is
            # importable but broken: a half-finished download, a wheel built
            # for the wrong platform, a native library that will not load (the
            # Windows torch DLL once). `--upgrade` would look at the version, decide it already
            # has it and do nothing at all, which is the one outcome that
            # helps nobody. `--no-cache-dir` for the same reason: a corrupt
            # cached wheel would otherwise be reinstalled faithfully.
            *(["--force-reinstall"] if reinstall else []),
            # And always: a cache holds every wheel downloaded (torch is about
            # 2 GB), kept after a finished install and after a stopped one.
            "--no-cache-dir",
            *_frozen_target_args(),
            # Every package, with its dependencies, comes from the lock and must match its hashes
            # (L-world-class-691): a file swapped on the index after the lock was written fails here.
            "--require-hashes",
            "--no-deps",
            "-r",
            str(lock),
            *constraint,
        ]
        _state.step = f"pip install {' '.join(extra.packages)}"
        process = subprocess.Popen(  # noqa: S603  # fixed args from the allowlist, no shell
            command,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            bufsize=1,
            creationflags=NO_WINDOW,
            env={**os.environ, "TMPDIR": str(pip_tmp), "TEMP": str(pip_tmp), "TMP": str(pip_tmp)},
        )
        _state.process = process
        if _state.cancelled:
            #: Stopped while pip was being launched (`cancel`'s no-process branch).
            process.terminate()
        for line in process.stdout or []:
            line = line.rstrip()
            if not line:
                continue
            _state.log.append(line)
            del _state.log[:-MAX_LOG_LINES]
            _state.step = line[:120]
        code = process.wait()
        _state.outcome = "completed" if code == 0 else "failed"
        if code != 0:
            _state.step = _pip_reason(_state.log, f"pip exited with code {code}")
        elif extra.id == "ocr":
            _install_ocr_binary(extra)
        else:
            _state.step = f"{extra.label} installed: restart Tessellate to use it."
        if code == 0:
            activate_frozen_extras()
            # The readers' children started with the old sys.path and PATH:
            # the next file starts fresh ones that see the new package.
            parse_guard.stop_all()
    except (OSError, subprocess.SubprocessError):
        # See `_run_uninstall`'s except block: same CodeQL
        # `py/stack-trace-exposure` shape, same fix: full detail to the log,
        # a generic fact to `_state.step`, which is what `/extras` returns.
        _logger.exception("Couldn't run pip to install %s", extra.label)
        _state.outcome = "failed"
        _state.step = "Couldn't run pip: see Settings, Logs for why."
    finally:
        _install_cleanup(extra, pip_tmp, before, constraints_copy)
        # Last, after the history row: a reader that waits for "not running"
        # (the Packages poll, a test) must find the row already written.
        _state.running = False


def _run_download_install(extra: Extra, reinstall: bool = False) -> None:
    """A download extra's install, in a worker thread, with the same
    bookkeeping as pip's: the step line, the log, the outcome, the task
    history. No restart: the files are read when the feature next runs.

    `reinstall` needs nothing extra here: `extra_downloads.install` always
    downloads afresh and replaces the folder whole."""
    try:
        extra_downloads.install(extra, _state)
        if _state.landed is not None:
            _state.landed()
        _state.outcome = "completed"
        _state.step = f"{extra.label} installed. It works now, offline."
    except extra_downloads.DownloadFailed as exc:
        _state.outcome = "failed"
        _state.step = extra_downloads.reason(exc.code, extra.label)
    except OSError:
        # A socket or disk error: the detail can carry a path, so it goes to
        # the log and the caller gets the fact (the CodeQL shape the pip
        # workers above already follow).
        _logger.exception("Couldn't download %s", extra.label)
        _state.outcome = "failed"
        _state.step = "Couldn't download it: check the connection, or see Settings, Logs for why."
    finally:
        if _state.cancelled:
            _state.outcome = "cancelled"
            _state.step = "Stopped before it finished."
        if _state.outcome == "failed":
            _logger.error("Installing %s failed: %s", extra.label, _state.step)
        else:
            _logger.info("Installed %s: %s", extra.label, _state.outcome)
        from tessellate.core import taskhistory

        taskhistory.record(
            "extra",
            f"Installing {extra.label}",
            _state.outcome,
            _state.step,
            duration_ms=(time.time() - _state.started) * 1000 if _state.started else None,
        )
        # Last, after the history row (see the pip worker above).
        _state.running = False


def _run_download_uninstall(extra: Extra) -> None:
    """Remove a download extra's folder."""
    try:
        extra_downloads.uninstall(extra)
        _state.outcome = "completed"
        _state.step = f"{extra.label} removed."
    except OSError:
        _logger.exception("Couldn't remove %s", extra.label)
        _state.outcome = "failed"
        _state.step = "Couldn't remove it: see Settings, Logs for why."
    finally:
        _state.running = False


def _claim(extra: Extra, step: str) -> None:
    """Mark `extra` as the one in hand. The caller holds `_lock`."""
    _state.running = True
    _state.extra_id = extra.id
    _state.outcome = ""
    _state.step = step
    _state.fraction = None
    _state.log = []
    _state.started = time.time()
    _state.cancelled = False
    _state.auto, _state.landed = False, None


def _busy() -> bool:
    """Something holds the installer: one package, or a bulk action between
    two of its packages (when `_state` is momentarily idle)."""
    return _state.running or _bulk.running


def _dispatch(func, *args: object, name: str = "") -> None:  # noqa: ANN001
    """Run an install, a removal or a bulk action on the job pool's one-wide
    `install` lane (`core/jobs.py`), never on a thread of its own: the pool
    is where background work is counted, and one wide is the one-pip-at-a-
    time rule made structural. Tests replace this to run the work inline.

    A pool that is shutting down drops the job (`enqueue` returns 0), and the
    claim taken for it would then hold the installer shut for the rest of the
    process; so it is let go here, with the reason where the screen reads it.
    """
    if jobs.enqueue("extras", func, *args, name=name):
        return
    _queue.clear()
    _state.running = False
    _state.outcome = "failed"
    _state.step = "Tessellate is shutting down, so nothing was started."
    if _bulk.running:
        _bulk.running = False
        _bulk.outcome = "failed"
        _bulk.message = _state.step


def _run_single(worker, extra: Extra, *args: object) -> None:  # noqa: ANN001
    try:
        worker(extra, *args)
    finally:
        _forget_footprints()
        _next_queued()


def _not_now(extra: Extra, reinstall: bool, queues: bool) -> tuple[bool, str] | None:
    """Refused or queued, or None to go ahead. The caller holds `_lock`."""
    if _busy() and not queues:
        return False, "Another install is already running."
    if is_installed(extra) and not reinstall:
        return False, f"{extra.label} is already installed."
    if not _busy():
        return None
    if _state.running and _state.extra_id == extra.id:
        return False, f"{extra.label} is already installing."
    if _waiting(extra.id):
        return False, f"{extra.label} is already waiting its turn."
    _queue.append((extra, reinstall))
    return True, f"Queued: {extra.label} installs when what is in hand has finished."


def _next_queued() -> None:
    """Start the next one waiting; asked again, the Offline lock may have gone on."""
    with _lock:
        if _busy() or not _queue:
            return
        extra, reinstall = _queue.pop(0)
        done = is_installed(extra) and not reinstall  # something else got there first
        refused = "" if done else _install_refusal(extra, reinstall) or _locked_refusal(extra.label)
        if not done:
            _claim(extra, "starting pip…" if extra.kind == "pip" else "Starting the download…")
        if refused:
            _state.running, _state.outcome, _state.step = False, "failed", refused
    if done or refused:
        return _next_queued()
    _release_captions_helper(extra)
    worker = _run_download_install if extra.kind == "download" else _run_install
    _dispatch(_run_single, worker, extra, reinstall, name=extra.label)


def start(
    extra_id: str, reinstall: bool = False, auto: bool = False, newer: Extra | None = None, landed: Callable[[], None] | None = None
) -> tuple[bool, str]:
    """Begin an install. Returns (started, message).

    Never raises on a bad id, the id comes from a request, and an unknown one
    is a thing to report rather than a stack trace.

    `reinstall` is the escape hatch for the state this cannot detect: the module
    imports, so the app reports it installed, and it does not actually work.
    Detection is `find_spec`, which answers "is it there", not "is it sound".

    `newer` is the same entry at a later pin, never a caller's (`bundled_updates`);
    `landed` runs once its files matched their hashes.

    While another is in hand a person's request waits its turn; the app's own
    (`auto`, `newer`) is refused, and its caller asks again."""
    extra = newer or EXTRAS_BY_ID.get(extra_id)
    if extra is None:
        return False, "No such extra."
    extra = newer or bundled_extras.current(extra)
    refused = _install_refusal(extra, reinstall) or _locked_refusal(extra.label)
    if refused:
        return False, refused
    queues = not auto and newer is None
    with _lock:
        answer = _not_now(extra, reinstall, queues)
    if answer:
        return answer
    _release_captions_helper(extra)
    with _lock:
        answer = _not_now(extra, reinstall, queues)
        if answer:
            return answer
        _claim(extra, "starting pip…" if extra.kind == "pip" else "Starting the download…")
        _state.auto, _state.landed = auto, landed
    worker = _run_download_install if extra.kind == "download" else _run_install
    _dispatch(_run_single, worker, extra, reinstall, name=extra.label)
    return True, f"{'Reinstalling' if reinstall else 'Installing'} {extra.label}."


#: What to stop before an extra's files are replaced, by extra id. The modules that
#: hold the files open register themselves (`on_release`) when they load, so this
#: module never imports them (a statement or an `importlib` call here is a cycle,
#: tests/test_no_import_cycles.py and tests/test_import_module_cycles.py); a
#: module that was never loaded holds nothing.
_RELEASE_HOOKS: dict[str, list[Callable[[], None]]] = {}


def on_release(ids: tuple[str, ...], hook: Callable[[], None]) -> None:
    """Run `hook` before any of the extras `ids` is installed over."""
    for extra_id in ids:
        _RELEASE_HOOKS.setdefault(extra_id, []).append(hook)


def _release_captions_helper(extra: Extra) -> None:
    """Stop what holds the extra's files open (the captions helper holds the
    model, the natural voice holds the voice file, which Windows cannot replace)
    before they are replaced or removed. It starts again on the next use."""
    for hook in _RELEASE_HOOKS.get(extra.id, ()):
        hook()


def _locked_refusal(what: str) -> str:
    """The Offline lock refuses an install before pip or a download starts: pip is a child
    process the connect hook cannot see (L-general-2211), and a download would only fail
    with a word about the connection (L-general-2214). A sentence, or ''."""
    try:
        egress.refuse_if_locked(what)
    except egress.OfflineLockError:
        # A fixed sentence built here, not the exception's text: nothing raised reaches a client.
        _logger.info("offline lock refused %s", what)
        return f"Offline lock is on: {what} needs the internet. Turn it off in Settings, Privacy."
    return ""


def _install_refusal(extra: Extra, reinstall: bool) -> str:
    """Why `extra` may not be installed now, or "". Checked before the lock
    and before `reinstall` is considered: an extra nothing calls is not made
    installable by asking twice."""
    if extra.unavailable:
        return f"{extra.label} isn't ready to install yet. {extra.unavailable}"
    if unavailable_reason(extra):
        return f"{extra.label} can't be installed here. {unavailable_reason(extra)}"
    if reinstall and not bundled.extra_bundled(extra.id):
        return _loaded_in_process_reason(extra)
    return bundled_extras.install_refusal(extra, reinstall)


def remove(extra_id: str) -> tuple[bool, str]:
    """Uninstall one extra. Same allowlist, same one-at-a-time rule.

    Deliberately does *not* refuse when the module is missing: an extra can be
    half-installed, pip's metadata present and the module unimportable, and
    the button that would fix that is this one.
    """
    extra = EXTRAS_BY_ID.get(extra_id)
    if extra is None:
        return False, "No such extra."
    blocked = removal_locked(extra) or _loaded_in_process_reason(extra)
    if blocked:
        return False, blocked
    _release_captions_helper(extra)
    with _lock:
        if _busy():
            return False, "Another install is already running."
        _claim(extra, "starting pip…" if extra.kind == "pip" else "Removing…")
    worker = _run_download_uninstall if extra.kind == "download" else _run_uninstall
    _dispatch(_run_single, worker, extra, name=extra.label)
    return True, f"Removing {extra.label}."


#: The old search engine, which a packaged build may still hold in its extras
#: folder from before search by meaning moved to fastembed (2026-10-27). Not in
#: EXTRAS: nothing offers to install it, only Settings, Search and index, Old
#: search files offers to remove it, by the same RECORD-driven removal as any
#: extra (`_run_uninstall`): these two packages and not their dependencies.
LEGACY_ENGINE = Extra(
    id="legacy-engine",
    label="The old search engine (PyTorch)",
    enables="",
    packages=("sentence-transformers", "torch"),
    module="torch",
    size="~1.4 GB",
)


def legacy_engine() -> dict | None:
    """What the old engine weighs in a packaged app's extras folder (`id`,
    `label`, `bytes`), or None: outside a packaged build, or with neither
    package there. A source install removes them with pip by hand
    (docs/TROUBLESHOOTING.md), so the app does not offer to touch its own venv."""
    if frozen_extras_dir() is None:
        return None
    _version, disk = footprint(LEGACY_ENGINE)
    return {"id": "engine", "label": LEGACY_ENGINE.label, "bytes": disk} if disk else None


def remove_legacy_engine() -> tuple[bool, str]:
    """Remove the old engine from a packaged app's extras folder, as a
    Background task. Same one-at-a-time rule as every install."""
    if legacy_engine() is None:
        return False, "The old search engine is not in this app's extras folder."
    with _lock:
        if _busy():
            return False, "Another install is already running."
        _claim(LEGACY_ENGINE, "Removing…")
    _dispatch(_run_single, _run_uninstall, LEGACY_ENGINE, name=LEGACY_ENGINE.label)
    return True, f"Removing {LEGACY_ENGINE.label}."


def start_bulk(action: str, ids: list[str] | None = None, bundle: str = "") -> tuple[bool, str]:
    """Install, remove or reinstall several extras, one after another, as one
    job on the pool. Returns (started, message).

    INBOX 595. The ids come from a request, so each one must be an entry of
    the allowlist and the whole request is refused otherwise: a bulk body is
    no more a place for a package name than a single install's path is. A
    bundle is resolved here, from `BUNDLES`, never from the client's list.

    Each package keeps its own guards, checked when its turn comes rather
    than up front (the state can change while the ones before it run): one
    that is not ready, already there, or held open by this process is
    skipped or failed with its own sentence, and the rest go on. One failing
    never stops the others.
    """
    if action not in BULK_ACTIONS:
        return False, "Choose install, remove or reinstall."
    if bundle:
        chosen = BUNDLES_BY_ID.get(bundle)
        if chosen is None:
            return False, "No such bundle."
        wanted = list(chosen.extras)
    else:
        wanted = list(ids or [])
    if not wanted:
        return False, "Choose at least one package."
    if any(extra_id not in EXTRAS_BY_ID for extra_id in wanted):
        return False, "No such extra."
    if action != "uninstall" and egress.offline_lock():
        return False, _locked_refusal("Installing packages")
    ordered = list(dict.fromkeys(wanted))
    with _lock:
        if _busy():
            return False, "Another install is already running."
        _bulk.running = True
        _bulk.action = action
        _bulk.bundle = bundle
        _bulk.items = [
            {"id": extra_id, "label": EXTRAS_BY_ID[extra_id].label, "outcome": "queued", "message": ""}
            for extra_id in ordered
        ]
        _bulk.started = time.time()
        _bulk.cancelled = False
        _bulk.outcome = ""
        _bulk.message = ""
    label = bulk_label(action, len(ordered))
    _dispatch(_run_bulk, name=label)
    return True, f"{label}."


def bulk_label(action: str, count: int) -> str:
    """"Installing 3 packages", for `/tasks`, the toast and the history."""
    doing = _BULK_VERBS.get(action, _BULK_VERBS["install"])[0]
    return f"{doing} {count} package{'' if count == 1 else 's'}"


def _run_bulk() -> None:
    """The bulk job: each package in the order asked, each reporting its own
    outcome, until the list ends or someone presses Quit."""
    try:
        for item in _bulk.items:
            if _bulk.cancelled:
                item["outcome"] = "cancelled"
                item["message"] = "Stopped before it started."
                continue
            item["outcome"] = "running"
            try:
                _run_bulk_item(item)
            except Exception:  # noqa: BLE001  # one package's surprise is never the batch's
                # Nothing from the request in the line (CodeQL, log injection):
                # the verb is looked up in a table of fixed words, and the
                # item's own outcome below names the package to the person.
                verb = {"install": "install", "uninstall": "uninstall", "reinstall": "reinstall"}.get(
                    _bulk.action, "change"
                )
                _logger.exception("Couldn't %s one package in a bulk batch", verb)
                item["outcome"] = "failed"
                item["message"] = "Couldn't finish it: see Settings, Logs for why."
            finally:
                _state.running = False
                _state.process = None
                _forget_footprints()
    finally:
        _finish_bulk()
        _next_queued()


def _uninstall_skip(extra, installed: bool) -> str:  # noqa: ANN001
    """Why a bulk uninstall passes this package by, or "" when it goes ahead."""
    if not installed:
        return "Not installed, so there was nothing to remove."
    return removal_locked(extra) or ""


def _bulk_refusal(item: dict, extra: Extra, action: str, installed: bool, reinstall: bool) -> bool:
    """Write the outcome of an item that is skipped or refused; True when it was."""
    if action == "uninstall":
        skipped = _uninstall_skip(extra, installed)
        if skipped:
            item["outcome"], item["message"] = "skipped", skipped
            return True
        refused = _loaded_in_process_reason(extra)
    else:
        if action == "install" and installed:
            item["outcome"] = "skipped"
            item["message"] = "Already installed."
            return True
        refused = _install_refusal(extra, reinstall)
        if refused and (extra.unavailable or unavailable_reason(extra)):
            #: Not a failure: the row says this before anyone presses
            #: anything, and a bundle that names it is still worth the rest.
            item["outcome"] = "skipped"
            item["message"] = refused
            return True
    if refused:
        item["outcome"] = "failed"
        item["message"] = refused
        return True
    return False


def _run_bulk_item(item: dict) -> None:
    """One package of a bulk action, with the guards its own button has."""
    extra = EXTRAS_BY_ID[item["id"]]
    action = _bulk.action
    installed = is_installed(extra)
    reinstall = action == "reinstall" and installed
    if _bulk_refusal(item, extra, action, installed, reinstall):
        return
    removing = action == "uninstall"
    with _lock:
        if extra.kind == "pip":
            _claim(extra, "starting pip…")
        else:
            _claim(extra, "Removing…" if removing else "Starting the download…")
    if removing:
        (_run_download_uninstall if extra.kind == "download" else _run_uninstall)(extra)
    elif extra.kind == "download":
        _run_download_install(extra, reinstall)
    else:
        _run_install(extra, reinstall)
    item["outcome"] = _state.outcome or "failed"
    item["message"] = _state.step
    if _state.outcome == "cancelled":
        _bulk.cancelled = True


def _finish_bulk() -> None:
    """The bulk's own ending: its outcome, one sentence for the history card
    naming what did not work, and the running flag down last."""
    items = _bulk.items
    total = len(items)
    done = [item for item in items if item["outcome"] == "completed"]
    failed = [item for item in items if item["outcome"] == "failed"]
    finished = _BULK_VERBS.get(_bulk.action, _BULK_VERBS["install"])[1]
    if _bulk.cancelled:
        _bulk.outcome = "cancelled"
    elif failed:
        _bulk.outcome = "failed"
    else:
        _bulk.outcome = "completed"
    parts = [f"{finished} {len(done)} of {total}."]
    if failed:
        parts.append("Not done: " + ", ".join(item["label"] for item in failed) + ".")
    if _bulk.cancelled:
        parts.append("Stopped before the rest.")
    if _bulk.action != "uninstall" and any(EXTRAS_BY_ID[item["id"]].kind == "pip" for item in done):
        parts.append("Restart Tessellate to use what was installed.")
    _bulk.message = " ".join(parts)
    from tessellate.core import taskhistory

    taskhistory.record(
        "extra",
        bulk_label(_bulk.action, total),
        _bulk.outcome,
        _bulk.message,
        duration_ms=(time.time() - _bulk.started) * 1000 if _bulk.started else None,
    )
    if failed:
        _logger.warning("%s: %s", bulk_label(_bulk.action, total), _bulk.message)
    _bulk.running = False


def _loaded_in_process_reason(extra: Extra) -> str:
    """Reported: faster-whisper install/reinstall/remove all silently failed
    on Windows after the dictation buttons had already been used once.

    A used model stays loaded in this process's memory for as long as it
    runs (`voice._loaded`), the whole point, since reloading one per request
    would be far too slow. Windows locks a native `.pyd`/DLL exclusively
    while any process has it mapped in, so pip can spawn, run, and still fail
    to actually replace those files; the failure then surfaces as a cryptic
    pip error in the install log rather than as this sentence. POSIX allows
    replacing a file that is held open elsewhere, which is why this was
    never seen from this sandbox.

    Only "voice" holds a native model like this today, the other extras
    either aren't native libraries or aren't cached across requests.
    """
    if extra.id == "needle":
        # The same Windows lock, on the needle engine: once a turn has used
        # it, `libcactus.dll` is mapped for the life of the process. Asked
        # through `sys.modules` so a status question never imports it.
        module = sys.modules.get("tessellate.ai.needle_provider")
        if module is not None and module.loaded():
            return (
                "Restart Tessellate first. The needle engine is loaded from an "
                "earlier turn, and Windows can't replace or delete it while it "
                "is in use: a restart releases it."
            )
        return ""
    if extra.id in CAPTIONS_IDS:
        # The helper is a child process of ours, not a mapped library, but a
        # run in progress is using both files.
        # Asked through `sys.modules`, like the needle engine above: captions that
        # were never imported are not running, and an import here is a cycle
        # (ai.captions reaches this module through captions_process and core.deps).
        captions = sys.modules.get("tessellate.ai.captions")
        return "Stop live captions first. They are using it." if captions is not None and captions.running() else ""
    if extra.id != "voice":
        return ""
    from tessellate.ai import voice

    if voice._loaded is not None:  # noqa: SLF001  # this module's whole job is knowing this
        return (
            "Restart Tessellate first. The voice model is loaded in memory from "
            "an earlier recording, and Windows can't replace those files while "
            "they're in use: a restart releases them."
        )
    return ""


def reset_for_tests() -> None:
    """Process-global state, like the job registry, tests have to clear it or
    one test's install leaks into the next one's assertions."""
    global _state, _bulk
    _queue.clear()
    _state = InstallState()
    _bulk = BulkState()
    _footprints.clear()


def install_blocking(extra_ids: list[str]) -> int:
    """Install each extra in turn and wait: the packaged installer's
    optional-packages page runs `Tessellate.exe --install-extras ...`
    (installer.iss), so the wizard and Settings -> Packages are one code
    path rather than a PowerShell copy that installed somewhere the app
    could not import from. Returns the number that failed."""
    failed = 0
    for extra_id in extra_ids:
        # Already there is done, not failed: an upgrade runs the wizard again
        # with the same boxes ticked, and `start` refuses an installed extra.
        extra = EXTRAS_BY_ID.get(extra_id)
        if extra is not None and not extra.unavailable and is_installed(extra):
            _logger.info("extra %s is already installed", extra_id)
            continue
        started, message = start(extra_id)
        if not started:
            _blocking_failure(f"extra {extra_id} not installed: {message}")
            failed += 1
            continue
        while current().running:
            time.sleep(0.5)
        if current().outcome != "completed":
            _blocking_failure(f"extra {extra_id} failed: {current().step}")
            failed += 1
    return failed


def _blocking_failure(line: str) -> None:
    """Why the wizard's install failed, in the log and on stderr. A windowed
    build's stderr is `logs/desktop-stdio.log` (`_ensure_std_streams`), the
    file the wizard's support text and the package check read; the logger
    alone left that file empty when `--install-extras` exited 1, so neither
    could say which package or which step had failed."""
    _logger.warning("%s", line)
    if sys.stderr is not None:
        sys.stderr.write(line + "\n")
        sys.stderr.flush()


def download_ready(extra_id: str) -> Path | None:
    """The installed folder of a download extra, or None. What the features
    that use one ask (the run sandbox, the needle provider), so none of them
    imports anything to find out. Here rather than in `extra_downloads` so
    that module never imports this one (CodeQL 429 to 431: an import cycle)."""
    extra = EXTRAS_BY_ID.get(extra_id)
    extra = bundled_extras.current(extra) if extra is not None else None
    if extra is None or extra.kind != "download" or not extra_downloads.is_installed(extra):
        return None
    return extra_downloads.folder(extra)


#: Names other modules and tests read through this one (a re-export is not an unused import).
__all__ = ['_TRANSLATE_BASE', '_TRANSLATE_LANGUAGES', '_TRANSLATE_PAIRS', 'TRANSLATE_PAIR_EXTRA']
