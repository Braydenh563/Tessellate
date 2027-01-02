"""One place that knows how to spawn a child process without a console.

Reported directly, about the packaged Windows build: "random terminal
windows which appear at the top appearing and disappearing after a second
while I navigated throughout the app".

The cause is a Windows rule rather than a bug in any one call site. The
packaged app is a GUI-subsystem process (``pythonw.exe`` in a source
install, a ``console=False`` PyInstaller build when frozen), so it owns no
console. When such a process starts a *console-subsystem* child, and
``docker.exe``, ``pip.exe``, ``tesseract.exe``, ``winget.exe`` and
``python.exe`` all are, Windows allocates a brand new console window for
it, shows it, and destroys it when the child exits. Every probe the app
makes in the background therefore blinks a black window over whatever the
person was doing. Nothing about the app's own windowing changes that: the
flag has to be on the spawn.

``CREATE_NO_WINDOW`` is that flag. It tells Windows to give the child a
console it never shows, so the child's own stdout/stderr pipes keep
working exactly as they did (which matters: `extras.py` and
`searxng_manager.py` both read a child's output line by line to drive a
progress bar) while nothing appears on screen.

``NO_WINDOW`` is ``0`` off Windows, and ``subprocess`` accepts
``creationflags=0`` on every platform: it only rejects a *non-zero* value
on POSIX. So call sites pass it unconditionally rather than each carrying
its own ``sys.platform`` branch, which is how six copies of the same magic
number got here in the first place.

`tests/test_subprocess_no_window.py` fails the build when a new spawn in
`src/` forgets it, because the symptom shows up only in a packaged build
on one operating system, which is the furthest a defect can be from the
person who introduces it.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

#: Windows' ``CREATE_NO_WINDOW``. Deliberately spelled out rather than
#: taken from ``subprocess.CREATE_NO_WINDOW``, which does not exist as an
#: attribute on POSIX builds of CPython, so importing it would need the
#: same platform branch this constant exists to remove.
CREATE_NO_WINDOW = 0x08000000

#: What to pass as ``creationflags``. Zero off Windows.
NO_WINDOW = CREATE_NO_WINDOW if sys.platform == "win32" else 0


def last_words(proc: subprocess.Popen, log: Path, lines: int = 6) -> str:
    """How a child that never came up ended, and the end of what it wrote, for the app's own Logs: a person sees those,
    and never the child's file. A crash inside Windows (an instruction the processor lacks) is a code and no words."""
    try:
        code = proc.wait(timeout=1)  # its pipe closes a moment before the process is gone
    except subprocess.TimeoutExpired:
        code = None
    ended = "it was still starting" if code is None else f"it ended with code {code:#x}" if abs(code) > 255 else f"it ended with code {code}"
    try:
        said = " | ".join(log.read_text(encoding="utf-8", errors="replace").split("\n")[-lines - 1 :]).strip(" |")
    except OSError:
        said = ""
    return f"{ended}{': ' + said[-600:] if said else ''}"


def stop_piped(proc: subprocess.Popen) -> None:
    """Ends a helper child that talks over pipes: its stdin closes (that alone ends it), then terminate, then kill."""
    try:
        if proc.stdin:
            proc.stdin.close()
    except OSError:
        pass  # already closed by a dead child
    if proc.poll() is None:
        proc.terminate()
        try:
            proc.wait(timeout=3)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(timeout=3)
    #: Only once the child is gone: a reader thread holds the pipe's lock while it waits for a line.
    try:
        if proc.stdout:
            proc.stdout.close()
    except OSError:
        pass  # already closed by a dead child
