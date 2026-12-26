"""The launcher's command-line tools (MCP, markdown export, password reset, repair), the start-up splash and the console-window helpers.

Moved out of `__main__.py` whole (L-world-class-914, a pure move); `__main__` imports every name back. Imports nothing from `__main__`: it must not (`python -m tessellate` runs that file as `__main__`).
"""

from __future__ import annotations

import logging
import os
import sys
import time
from pathlib import Path

from tessellate.core import launch_status

logger = logging.getLogger("tessellate.launcher")


def _bootloader_splash():
    """`pyi_splash`, when the bootloader really opened a splash, else None.

    **The environment variable is checked before the import, not after.**
    PyInstaller bundles `pyi_splash` into any build whose code names it, with
    or without a `Splash` in the spec, and importing it where the bootloader
    made no splash prints a traceback ("The environment does not allow
    connecting to the splash screen", `KeyError: '_PYI_SPLASH_IPC'`) on the
    way to failing. This spec has had no splash since 0.3.3, so every launch
    of the packaged app wrote that traceback into `desktop-stdio.log`, twice,
    the first thing anyone reading a support bundle saw (measured on the
    Linux build of the Windows spec). `_PYI_SPLASH_IPC` is what the
    bootloader sets when it has a splash to talk to.
    """
    if "_PYI_SPLASH_IPC" not in os.environ:
        return None
    try:
        import pyi_splash  # type: ignore[import-not-found]
    except Exception:  # noqa: BLE001  # ImportError, or the module's own failure
        logger.debug("_bootloader_splash: ImportError, or the module's own failure", exc_info=True)
        return None
    return pyi_splash


def _splash_status(text: str) -> None:
    """Say what the app is doing on the packaged exe's bootloader splash.

    The splash is a still card (tessellate.spec); this line under its rule is
    the part that moves, so a slow first launch reads as work, not a hang.
    Does nothing outside a PyInstaller build made with a splash."""
    pyi_splash = _bootloader_splash()
    if pyi_splash is None:
        return
    try:
        pyi_splash.update_text(text)
    except Exception as exc:  # noqa: BLE001  # the status line is cosmetic
        logger.debug("couldn't update the bootloader splash: %s", exc)


def _close_bootloader_splash() -> None:
    """Take down the packaged exe's bootloader splash (tessellate.spec's
    `Splash`), if this is a packaged build that has one.

    `pyi_splash` exists only inside a PyInstaller build made with a splash,
    so its absence is the normal case everywhere else, not an error. Closed
    once the app window is shown rather than when it is created: between the
    two there is nothing on screen, which is the gap the splash is for.
    """
    pyi_splash = _bootloader_splash()
    if pyi_splash is None:
        return
    try:
        pyi_splash.close()
    except Exception as exc:  # noqa: BLE001  # a splash that won't close must not stop the app
        logger.debug("couldn't close the bootloader splash: %s", exc)


def _start_frozen_splash() -> None:
    """Put scripts/splash.ps1 on screen for the packaged Windows exe.

    The owner: a blank window titled "tk" after a double-click, and then no
    splash at all once PyInstaller's Tcl/Tk card was dropped (0.3.3). The exe
    never runs start.bat, so it shows the same PowerShell card start.bat does,
    driven by the same MM_SPLASH_FILE protocol: `_close_launch_splash` deletes
    the file once the loading window is up, and the atexit backstop deletes it
    if this process dies first. Never raises: a splash that fails to start
    must not stop the app.
    """
    if sys.platform != "win32" or not getattr(sys, "frozen", False) or os.environ.get("MM_SPLASH_FILE"):
        return
    base = Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent))
    script = base / "scripts" / "splash.ps1"
    if not script.is_file():
        return
    import atexit
    import subprocess
    import tempfile

    from tessellate.core.subproc import NO_WINDOW

    path = Path(tempfile.gettempdir()) / f"mm_splash_{os.getpid()}.txt"
    shell = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32" / "WindowsPowerShell" / "v1.0" / "powershell.exe"
    argv = [str(shell) if shell.is_file() else "powershell", "-NoProfile", "-ExecutionPolicy", "Bypass",
            "-WindowStyle", "Hidden", "-File", str(script), "-StatusFile", str(path), "-MaxMinutes", "3"]
    icon = base / "frontend" / "icon.ico"
    if icon.is_file():
        argv += ["-IconPath", str(icon)]
    #: The splash reads its colours (core/opening.py) and names the folder from here, as start.bat's does.
    from tessellate.core.config import resolved_data_dir

    argv += ["-DataDir", str(resolved_data_dir())]
    try:
        path.write_text("1|1|Start|Opening Tessellate|active\n", encoding="utf-8")
        subprocess.Popen(argv, creationflags=NO_WINDOW, stdin=subprocess.DEVNULL,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, close_fds=True)
    except OSError as exc:
        logger.debug("couldn't start the packaged splash: %s", exc)
        return
    os.environ["MM_SPLASH_FILE"] = str(path)
    atexit.register(lambda: path.unlink(missing_ok=True))


def _close_launch_splash() -> None:
    """Take down start.bat's pre-Python splash, if there is one.

    The launcher shows a window (scripts/splash.ps1) for the phase before this
    process exists at all, the git pull, building .venv, and a pip install
    that can run to minutes. That window watches the file named in
    MM_SPLASH_FILE and closes when it disappears, so this is the whole
    protocol: delete the file.

    Called the instant *this* process's own loading window is on screen, not
    earlier and not later. Earlier leaves a gap with nothing on screen at the
    slowest possible moment, which is the problem the splash exists to solve;
    later leaves two windows stacked, with an always-on-top one covering the
    real progress bar.

    Never raises. A missing variable, a file already gone, a permission error
    on TEMP: none of those are reasons to fail a launch that has otherwise
    got this far.
    """
    path = os.environ.get("MM_SPLASH_FILE")
    if not path:
        return
    _finish_splash_start_step(path)
    try:
        os.remove(path)
    except OSError as exc:
        logger.debug("couldn't close the launch splash: %s", exc)


def _finish_splash_start_step(path: str) -> None:
    """Tick the launcher's last step before its window goes, so the splash
    ends on a finished list rather than on four of five.

    Reported three times, the last with a screenshot of exactly this window:
    Update, Python, Dependencies and Desktop window all ticked, Start on a blue
    dot, "4 of 5 steps done", and then the app. The two rounds before this one
    were real bugs in start.bat; this is not one. start.bat deliberately leaves
    Start active in desktop mode, because this process's own loading window
    inherits the same list and owns that step until the server answers, and
    ticking it in both would put two Starts in one list. So the splash was
    always going to end one step short, correctly, and that is still what a
    person sees: a progress bar that gives up a step from the end.

    The launcher's *own* Start step really is finished at this line, though.
    It has built the environment, started this process, and this process has a
    window ready to show: the handover is the completion, which is exactly what
    browser mode has always written ("Handed over to the app"). Desktop mode
    can say the same thing to the same file.

    **Appended here rather than in start.bat**, and the ordering is the whole
    trick: `_loading_html()` has already read this file by the time this runs
    (see `_run_desktop`, the window is created first), so the list this process
    seeds itself with still says Start is active, and its own row re-activates
    and finishes on its own. The two windows tell one continuous story instead
    of two Starts.

    A beat before the delete, because splash.ps1 polls at 250ms: written and
    removed in the same instant, the finished state would never be rendered.

    Never raises, for the same reason the delete below does not: a missing
    file, a permission error on TEMP, a malformed history, none of them are
    reasons to fail a launch that has otherwise got this far.
    """
    try:
        steps = launch_status.summarise(launch_status.read_file(path))
        if not steps:
            return
        last = steps[-1]
        if last.done or last.failed:
            return
        with open(path, "a", encoding="utf-8") as handle:
            handle.write(f"{last.step}|{last.total}|{last.title}|Handed over to the app|done\n")
        # Two of the splash's own poll ticks, so the completed list is drawn
        # and read rather than flashed. The window is the only thing on screen
        # at this point (`webview.start()` has not run yet), so this cannot
        # leave two windows stacked, which is the failure the delete below is
        # timed to avoid.
        time.sleep(0.5)
    except (OSError, ValueError, IndexError) as exc:
        logger.debug("couldn't tick the launcher's last step: %s", exc)


def _ancestor_console_hwnds(own_hwnd: int | None) -> list[int]:
    """Every other visible top-level window owned by this process's parent
    chain (the shell that launched it, cmd.exe, and above that whatever
    hosts it), skipping `own_hwnd` if it's already in that chain.

    `GetConsoleWindow()` alone is reported not to be enough: hiding it was
    seen live to change which window has focus without making anything
    disappear: the one failure mode that fits is Windows Terminal, whose
    ConPTY plumbing means the handle a child process gets back from
    `GetConsoleWindow()` can belong to a hidden pseudo-console host rather
    than the actual on-screen terminal tab (that window belongs to
    WindowsTerminal.exe, several processes up, not to conhost.exe or to
    this Python process at all). Walking the real parent-process chain and
    hiding whatever top-level windows those processes own is a second,
    independent way to reach the actual visible window regardless of which
    terminal is hosting it, legacy conhost included, where this usually
    just finds the same window `_get_console_hwnd` already did.

    Unverified on real Windows, same as the rest of this file's console
    handling: every step is wrapped so a wrong assumption here degrades to
    "did nothing extra" rather than crashing the launcher.
    """
    import ctypes
    import ctypes.wintypes as wintypes

    hwnds: list[int] = []
    try:
        kernel32 = ctypes.windll.kernel32
        user32 = ctypes.windll.user32

        class PROCESSENTRY32(ctypes.Structure):
            _fields_ = [
                ("dwSize", wintypes.DWORD),
                ("cntUsage", wintypes.DWORD),
                ("th32ProcessID", wintypes.DWORD),
                ("th32DefaultHeapID", ctypes.c_void_p),
                ("th32ModuleID", wintypes.DWORD),
                ("cntThreads", wintypes.DWORD),
                ("th32ParentProcessID", wintypes.DWORD),
                ("pcPriClassBase", ctypes.c_long),
                ("dwFlags", wintypes.DWORD),
                ("szExeFile", ctypes.c_char * 260),
            ]

        TH32CS_SNAPPROCESS = 0x00000002
        snapshot = kernel32.CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0)
        if snapshot == -1:
            return hwnds
        try:
            parent_of: dict[int, int] = {}
            entry = PROCESSENTRY32()
            entry.dwSize = ctypes.sizeof(PROCESSENTRY32)
            if kernel32.Process32First(snapshot, ctypes.byref(entry)):
                while True:
                    parent_of[entry.th32ProcessID] = entry.th32ParentProcessID
                    if not kernel32.Process32Next(snapshot, ctypes.byref(entry)):
                        break
        finally:
            kernel32.CloseHandle(snapshot)

        # Up to the shell (cmd.exe) and whatever hosts *that*, start.bat's
        # own self-update relaunch (os.execv-free here, but the tray's
        # Restart uses it elsewhere) means this can legitimately be several
        # levels, not just one; capped so a corrupt/cyclic PPID chain (a
        # dead process's PID reused by something unrelated) can't loop.
        ancestry: set[int] = set()
        pid = os.getpid()
        for _ in range(8):
            parent = parent_of.get(pid)
            if not parent or parent in ancestry or parent == 0:
                break
            ancestry.add(parent)
            pid = parent
        if not ancestry:
            return hwnds

        found: list[int] = []
        WNDENUMPROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

        def _each_window(hwnd, _lparam):
            if hwnd == own_hwnd or not user32.IsWindowVisible(hwnd):
                return True
            owner_pid = wintypes.DWORD()
            user32.GetWindowThreadProcessId(hwnd, ctypes.byref(owner_pid))
            # GetWindow(hwnd, GW_OWNER) != 0 means this is a child/owned
            # window (a dialog, a tooltip) rather than a real top-level
            # shell window: skipping those keeps this to "the terminal
            # window itself", not every popup any ancestor process has open.
            GW_OWNER = 4
            if owner_pid.value in ancestry and not user32.GetWindow(hwnd, GW_OWNER):
                found.append(hwnd)
            return True

        user32.EnumWindows(WNDENUMPROC(_each_window), 0)
        hwnds = found
    except Exception as exc:
        logger.warning("couldn't walk the parent process chain for console windows: %s", exc, exc_info=True)
    return hwnds


def _window_class_name(hwnd: int) -> str:
    """Diagnostic only: which window class actually owns a handle, so a log
    line can tell "ConsoleWindowClass" (legacy conhost, expected to hide
    cleanly) apart from anything else (Windows Terminal's own class,
    or a handle that isn't what was intended at all) without needing
    someone to attach a debugger to find out."""
    import ctypes

    try:
        buf = ctypes.create_unicode_buffer(256)
        ctypes.windll.user32.GetClassNameW(hwnd, buf, 256)
        return buf.value or "?"
    except Exception:  # noqa: BLE001  # a diagnostic label for a log line; "?" is the answer
        logger.debug("_window_class_name: a diagnostic label for a log line; '?' is the answer", exc_info=True)
        return "?"


def _console_window_targets(console_hwnd: int) -> dict[int, str]:
    """Every window this app will show/hide together as "the console":
    `console_hwnd` itself plus whatever `_ancestor_console_hwnds` finds,
    each mapped to its window class name for the diagnostic log line in
    `_apply_console_visibility`. Split out from applying visibility so the
    startup path and the tray's live toggle act on the exact same set
    computed once, rather than the ancestor walk (a live enumeration) maybe
    disagreeing with itself between two separate calls.
    """
    targets = {console_hwnd: _window_class_name(console_hwnd)}
    for hwnd in _ancestor_console_hwnds(console_hwnd):
        targets.setdefault(hwnd, _window_class_name(hwnd))
    return targets


def _apply_console_visibility(targets: dict[int, str], hidden: bool) -> None:
    """Hide or show a set of windows found by `_console_window_targets`, and
    say what actually happened, reported live that the startup hide "just
    changes what window is currently focused" rather than making anything
    disappear, which a silent `ShowWindow` call gives no way to diagnose
    after the fact. Every step here is logged (visible in Settings -> Logs,
    or on stdout if the console itself is what's being tested) so the
    *next* report can say which of these actually ran and what Windows
    said back, instead of "still doesn't work."
    """
    import ctypes

    user32 = ctypes.windll.user32
    SW_HIDE, SW_SHOW = 0, 5
    for hwnd, class_name in targets.items():
        # One bad handle/API surface must not stop the rest, same reasoning
        # as the AppUserModelID call's own try/except: an unexpected
        # ctypes.windll shape this wasn't tested against should degrade to
        # "skipped one window, logged why" rather than take the whole
        # attempt down.
        try:
            was_visible = bool(user32.IsWindowVisible(hwnd))
            user32.ShowWindow(hwnd, SW_HIDE if hidden else SW_SHOW)
            now_visible = bool(user32.IsWindowVisible(hwnd))
            logger.info(
                "console %s: hwnd=%s class=%r was_visible=%s now_visible=%s",
                "hide" if hidden else "show", hwnd, class_name, was_visible, now_visible,
            )
        except Exception as exc:
            logger.warning(
                "couldn't %s hwnd=%s class=%r: %s",
                "hide" if hidden else "show", hwnd, class_name, exc,
                exc_info=True,
            )


def _run_mcp(print_config: bool = False) -> int:
    """The stdio MCP server (`mcp_server.serve`) for the packaged app, which
    cannot run `python -m tessellate.mcp_server` (its exe is the interpreter).

    The protocol lives on file descriptors 0 and 1, opened here rather than
    read from `sys.stdin`/`sys.stdout`: a windowed build has no console, so
    `_ensure_std_streams` has already pointed `sys.stdout` at a log file, and
    an MCP client launches the exe with pipes on those descriptors. If they
    are not there the client gets a message on stderr and a non-zero exit
    instead of a hang. Live behaviour of a windowed exe is "needs device"."""
    # Both descriptors open in one `with`, so each is closed however the block ends;
    # an OSError from the opens themselves means no client is on the other end.
    opened = False
    try:
        with open(0, encoding="utf-8", closefd=False) as stdin, open(1, "w", encoding="utf-8", newline="\n", closefd=False) as stdout:
            opened = True
            from tessellate import mcp_server

            if print_config:  # `--mcp --print-config`: the client's JSON, then exit (no stdin needed)
                code = mcp_server.print_config(stdout)
                stdout.flush()
                return code
            mcp_server.serve(stdin=stdin, stdout=stdout)
    except OSError:
        if opened:
            raise
        print("Tessellate --mcp needs standard input and output from an MCP client.", file=sys.stderr)
        return 2
    return 0


def _export_markdown(destination: str, leave_private: bool = False) -> int:
    """Write the Markdown export zip to `destination`, with no server.

    Exists for the uninstallers: `./uninstall.sh --export ~/notes.zip`
    should be able to take someone's notes out before `--delete-data`
    removes them, on a machine where the app is exactly what is being
    removed and a browser download is not an option.

    It calls the same `build_markdown_export` the Settings download uses,
    so there is one archive format and not two. A destination that names a
    directory gets the default filename inside it, which is what someone
    typing `--export .` means.
    """
    from tessellate.ai import wiring
    from tessellate.api.export_rows import export_rows
    from tessellate.api.routes_settings_transfer import build_markdown_export
    from tessellate.core import deps

    target = Path(destination).expanduser()
    if target.is_dir():
        target = target / "tessellate-markdown.zip"
    if target.suffix.lower() != ".zip":
        target = target.with_suffix(".zip")
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        print(f"Could not create {target.parent}: {exc}")
        return 1

    wiring.register()
    db = deps.get_db()
    with db.session() as session:
        #: No password is asked for here, so a private note has no text to write: said, not silent.
        private = 0 if leave_private else sum(1 for e in export_rows(session, ("note",))[1] if e.is_private)
        payload = build_markdown_export(session, leave_private=leave_private)
    try:
        target.write_bytes(payload)
    except OSError as exc:
        print(f"Could not write {target}: {exc}")
        return 1
    print(f"Exported your notes to {target} ({len(payload) // 1024} KB).")
    if private:
        said = "1 private note is" if private == 1 else f"{private} private notes are"
        print(f"{said} in it without the text. Export from the app after unlocking to take the text out, "
              "or add --leave-private to leave them out.")
    return 0


def _password_exists(db) -> bool:  # noqa: ANN001  # a DatabaseManager
    """Whether the notebook has a password (a user row). Read at launch so
    LAN mode never binds beyond loopback without one (SEC-01)."""
    from sqlalchemy import select

    from tessellate.core.database import User

    try:
        with db.session() as session:
            return session.scalar(select(User.id).limit(1)) is not None
    except Exception:  # noqa: BLE001  # an unreadable DB: the safe answer is "no"
        logger.debug("_password_exists: an unreadable DB: the safe answer is 'no'", exc_info=True)
        return False


def _reset_password() -> int:
    """Forgotten password: clear the credential so setup runs again.

    The terminal door to `core.password_reset.reset_password`, which the lock
    screen's "I don't have it" path (`POST /auth/reset`) calls too, so the two
    leave the same notebook behind (INBOX 663). This door asks for a typed
    RESET and says what happened; the work is all in the shared function.

    It is honest about the two halves of what happens, because they are very
    different:

    - Ordinary notes are NOT encrypted with the password. They are plain rows
      in SQLite, and they come back untouched.
    - Private notes ARE. Their data key is wrapped with a key derived from the
      password, so without it (or a recovery key, which the lock screen takes)
      they cannot be decrypted by anyone, including this command. Clearing the
      credential leaves them sealed for good.
    """
    from sqlalchemy import select

    from tessellate.core import deps, password_reset
    from tessellate.core.database import User

    config = deps.get_config()
    db = deps.get_db()
    with db.session() as session:
        if session.scalar(select(User)) is None:
            print("No password is set, start the app and it will ask you to choose one.")
            return 0
        private_count = password_reset.private_note_count(session)

        print(f"Notebook: {config.data_dir}")
        print("\nClearing the password will let you set a new one next start.")
        print("  · Your ordinary notes, documents, boards and settings are not encrypted and are kept.")
        if private_count:
            print(
                f"  · Your {private_count} PRIVATE note(s) are encrypted with the "
                "current\n    password. Without it, or your recovery key, they stay "
                "sealed for good:\n    not this command, not anyone, can open them."
            )
            print(
                "    Have a recovery key? Use \"Forgot your password?\" on the lock "
                "screen instead,\n    which keeps them."
            )
        else:
            print("  · You have no private notes, so nothing is unrecoverable.")

        #: The packaged app has no console, so there is nothing to read the
        #: answer from; the flag itself is the confirmation there (it cannot
        #: be typed by accident from a shortcut). A terminal still asks.
        if sys.stdin is None:
            print("No console to confirm on: the --reset-password flag is taken as the answer.")
        else:
            answer = input("\nType RESET to confirm: ").strip()
            if answer != "RESET":
                print("Cancelled: nothing was changed.")
                return 1

        outcome = password_reset.reset_password(session, config)

    print("\nPassword cleared. Start the app and it will ask you to set a new one.")
    if outcome.lan_was_on:
        print(
            "Other devices on this network can no longer open this notebook. "
            "Turn that back on in Settings once a new password is set."
        )
    if outcome.private_notes:
        print("The private notes that were encrypted with the old password stay sealed.")
    return 0


def _repair_install() -> None:
    """What the "Repair Tessellate" shortcut (packaging/windows/
    installer.iss, beside the ordinary Start Menu one) runs, and what
    `--reinstall` means on a packaged build: INBOX 253, "automatically
    recoverable and revivable for the user with one click."

    A packaged build has no venv to rebuild - it is a single frozen
    PyInstaller folder, not a checkout with its own Python environment
    (see this module's own docstring, and CLAUDE.md section 7's install
    line, which is source-checkout-only) - so `--reinstall` here does not
    mean what it means in start.sh/start.bat. What a frozen desktop build
    *can* get stuck in is its own cached window profile: `_run_desktop`
    below passes `private_mode=False` and a fixed `storage_path` on
    purpose, so settings and theme survive between ordinary launches, and
    that is also the one thing CLAUDE.md's own trap note records as having
    cost a full session's worth of "my bugs are still there" reports before
    the cache-busting fix (`RevalidatedStatic`, now a content hash per asset URL) landed.
    Clearing it is the same safety net that fix already relies on working,
    just reachable without a terminal.

    Never touches notes, attachments or preferences - those live in the
    database and in `<data dir>/preferences.json`, both untouched by a bad
    browser cache - and never asks for confirmation, unlike
    `_reset_password`: nothing this clears is unrecoverable, it just gets
    rebuilt fresh on the very next line this function returns to.
    """
    import shutil

    from tessellate.core.config import resolved_data_dir

    data_dir = resolved_data_dir()
    storage = data_dir / "webview"
    if storage.exists():
        shutil.rmtree(storage, ignore_errors=True)
        print(f"Repaired: cleared the cached window profile at {storage}.")
    else:
        print("Repaired: nothing cached to clear.")
