"""The desktop launcher's relaunch, restart and desktop-start helpers: the hidden relaunch, restart in place, the console-mode restart, the WebView2 check and the app icon.

`__main__` imports every name back, so `launcher._spawn_desktop` and the rest read as before. Imports nothing from `__main__`: it must not (`python -m tessellate` runs that file as `__main__`).
"""

from __future__ import annotations

import logging
import os
import sys
import time
from pathlib import Path



logger = logging.getLogger("tessellate.launcher")


def _pythonw_path() -> Path | None:
    """`pythonw.exe` next to the interpreter currently running this, the
    windowless CPython build every standard Windows install/venv ships
    alongside `python.exe`. None if it isn't there (a non-standard Python
    build) or this isn't Windows."""
    if sys.platform != "win32":
        return None
    candidate = Path(sys.executable).with_name("pythonw.exe")
    return candidate if candidate.is_file() else None


#: The flags start.bat understands; any other app flag is not carried through it.
_BAT_FLAGS = ("--desktop", "--no-browser")


def _launcher_bat() -> Path | None:
    """`start.bat` beside this source checkout, when Windows should restart
    through it (L968: Restart now ran `python -m tessellate` directly, so the
    venv check, repair and update that start.bat does on every start were
    skipped). None for the packaged exe (it has no .bat) and off Windows."""
    if sys.platform != "win32" or getattr(sys, "frozen", False):
        return None
    candidate = Path(__file__).resolve().parents[2] / "start.bat"
    return candidate if candidate.is_file() else None


def _launcher_argv(bat: Path, args: list[str], restart_after: int | None) -> list[str]:
    """`cmd /c start.bat <flags it knows> --restart-after PID`."""
    keep = [a for a in args if a in _BAT_FLAGS]
    after = ["--restart-after", str(restart_after)] if restart_after else []
    return ["cmd", "/c", str(bat), *keep, *after]


def _restart_env() -> dict[str, str]:
    """This process's environment without what its launcher left there (`MM_*`).

    A restart is a new launch. Carried over, `MM_CHILD` made every Restart of a
    checkout that updates itself skip the update and the start-up window,
    `MM_UPDATED_FROM` told of the last update again, and the packaged app's
    `MM_SPLASH_FILE` kept its start-up window from opening.
    """
    return {k: v for k, v in os.environ.items() if not k.startswith("MM_")}


def _spawn_desktop(hidden: bool, restart_after: int | None = None):
    """Start a fresh `memorymap --desktop` process in the given console
    mode, independent of whatever process/window is calling this, the one
    spawn primitive `_maybe_relaunch_hidden` (startup), the tray's live
    toggle, and the Settings-triggered restart (`routes_settings.py`'s
    `/system/console-mode`) all share, so the three call sites can't drift
    into three slightly different flag combinations. Returns the `Popen`,
    or None if this isn't win32 or (for hidden) no pythonw.exe was found.

    `restart_after` is this process's pid when it is about to exit: the new
    process waits for it to be gone before anything else (`--restart-after`).
    """
    if sys.platform != "win32":
        return None
    after = ["--restart-after", str(restart_after)] if restart_after else []
    env = _restart_env() if restart_after else None  # the hidden hand-off is the same launch, its start-up window with it
    try:
        import subprocess

        if getattr(sys, "frozen", False):
            # The packaged exe is the interpreter and the app at once: no
            # `-m tessellate` (its argparse exits on `-m`, so Settings'
            # Restart closed the app and nothing came back), no pythonw.exe
            # beside it, and no console to show or hide either way.
            DETACHED_PROCESS = 0x00000008
            CREATE_NEW_PROCESS_GROUP = 0x00000200
            return subprocess.Popen(
                [sys.executable, "--desktop", *after],
                creationflags=DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP,
                close_fds=True,
                cwd=os.getcwd(),
                env=env,
            )
        # Only a restart goes round start.bat. The start-up hand-off to a hidden
        # copy is already past it, and through it the copy loses
        # `--hidden-relaunch` and hands off again, for ever.
        bat = _launcher_bat() if restart_after else None
        if bat is not None:
            # Through start.bat like any start; its own preference handling
            # hides the console (exit code 42 hand-off), so no flag per mode.
            CREATE_NO_WINDOW = 0x08000000
            CREATE_NEW_CONSOLE = 0x00000010
            return subprocess.Popen(
                _launcher_argv(bat, ["--desktop"], restart_after),
                creationflags=CREATE_NO_WINDOW if hidden else CREATE_NEW_CONSOLE,
                close_fds=True,
                cwd=str(bat.parent),
                env=env,
            )
        if hidden:
            pythonw = _pythonw_path()
            if pythonw is None:
                logger.warning(
                    "no pythonw.exe next to %s, can't relaunch console-less",
                    sys.executable,
                )
                return None
            # CREATE_NO_WINDOW: even pythonw.exe can end up with a console
            # if one is inherited from the parent rather than allocated
            # fresh: this refuses one outright. DETACHED_PROCESS: don't
            # inherit this process's own console/handles either, so the new
            # process is fully independent of whatever cmd/terminal window
            # launched it: which is what lets that window close on its own
            # once this process exits, instead of staying open because
            # something it spawned is still attached to it.
            CREATE_NO_WINDOW = 0x08000000
            DETACHED_PROCESS = 0x00000008
            return subprocess.Popen(
                [str(pythonw), "-m", "tessellate", "--desktop", "--hidden-relaunch", *after],
                creationflags=CREATE_NO_WINDOW | DETACHED_PROCESS,
                close_fds=True,
                cwd=os.getcwd(),
                env=env,
            )
        # Going visible: a plain python.exe (console-subsystem) child with
        # CREATE_NEW_CONSOLE explicitly gets a fresh console from Windows
        # regardless of whether this process, hidden/console-less, if it
        # got here via the pythonw.exe path above, has one of its own to
        # offer it.
        CREATE_NEW_CONSOLE = 0x00000010
        return subprocess.Popen(
            [sys.executable, "-m", "tessellate", "--desktop", *after],
            creationflags=CREATE_NEW_CONSOLE,
            close_fds=True,
            cwd=os.getcwd(),
            env=env,
        )
    except Exception as exc:
        logger.warning("couldn't relaunch in %s console mode: %s", "hidden" if hidden else "visible", exc, exc_info=True)
        return None


def restart_in_console_mode(hidden: bool) -> bool:
    """Public entry point for switching Dev view / User view from outside
    this process entirely: the HTTP route Settings' own toggle calls
    (`/system/console-mode`), which runs on the server thread and has no
    access to pywebview's `window`/`icon` objects the tray's own toggle
    uses for a tidier teardown. Spawns the replacement first and only exits
    this process if that succeeded, so a failed relaunch (no pythonw.exe,
    Windows refused the spawn) leaves the running app running rather than
    killing it for nothing.
    """
    process = _spawn_desktop(hidden, restart_after=os.getpid())
    if process is None:
        return False
    _stop_background_work()
    _leave()
    return True  # unreachable: _leave() never returns; keeps every path explicit


#: Arguments a relaunch never carries over: a restart is not a repair, and
#: the pid to wait for is this process's own, added fresh.
_NOT_CARRIED = ("--reinstall", "--hidden-relaunch")


def _relaunch_argv() -> list[str]:
    """This launch's command line, for a fresh copy of it."""
    rest: list[str] = []
    skip = False
    for arg in sys.argv[1:]:
        if skip:
            skip = False
            continue
        if arg == "--restart-after":
            skip = True
            continue
        if arg in _NOT_CARRIED or arg.startswith("--restart-after="):
            continue
        if arg == "--in-background" and sys.platform == "win32":
            arg = "--desktop"  # a restart somebody asked for comes back with its window
        rest.append(arg)
    bat = _launcher_bat()
    if bat is not None:
        return _launcher_argv(bat, rest, os.getpid())
    head = [sys.executable] if getattr(sys, "frozen", False) else [sys.executable, "-m", "tessellate"]
    return [*head, *rest, "--restart-after", str(os.getpid())]


def _spawn_detached(argv: list[str]):  # noqa: ANN202  # a Popen, or None
    """Start `argv` free of this process, which is about to exit.

    Windows: the packaged app detached (it has no console); a source launch
    in a console of its own, as `start.bat` gave it. Elsewhere: a session of
    its own, so the terminal closing does not end it, with its output in the
    data folder's `restart.log` rather than a terminal it no longer owns.
    """
    import subprocess

    try:
        if sys.platform == "win32":
            if getattr(sys, "frozen", False):
                flags = 0x00000008 | 0x00000200  # DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP
            else:
                flags = 0x00000010  # CREATE_NEW_CONSOLE
            return subprocess.Popen(argv, creationflags=flags, close_fds=True, cwd=os.getcwd(), env=_restart_env())  # noqa: S603
        from tessellate.core.config import resolved_data_dir
        from tessellate.core.subproc import NO_WINDOW

        log_path = Path(resolved_data_dir()) / "restart.log"
        with open(log_path, "ab") as log:
            return subprocess.Popen(  # noqa: S603
                argv, stdin=subprocess.DEVNULL, stdout=log, stderr=log,
                start_new_session=True, close_fds=True, cwd=os.getcwd(), creationflags=NO_WINDOW,
                env=_restart_env(),
            )
    except OSError as exc:
        logger.warning("couldn't start a new copy to restart into: %s", exc)
        return None


def _wait_for_exit(pid: int, timeout: float = 30.0) -> bool:
    """Wait for the process this one replaces to be gone (its port and the
    notebook's lock with it). True when it went; after `timeout` the launch
    carries on and the single-instance check decides, as it always did."""
    from tessellate.core import instance_lock

    deadline = time.monotonic() + timeout
    while instance_lock.pid_alive(pid):
        if time.monotonic() > deadline:
            logger.warning("the copy being restarted (pid %s) is still running", pid)
            return False
        time.sleep(0.1)
    return True


def _maybe_relaunch_hidden(show_on_startup: bool, already_relaunched: bool):
    """"User view", done properly: instead of creating a console and then
    trying to hide it, which `ShowWindow`/`GetConsoleWindow` turned out
    not to reliably do, reported live as hiding "just changes what window
    is currently focused" without anything actually disappearing, the
    likely cause being Windows Terminal's ConPTY plumbing returning a
    handle to a hidden pseudo-console host rather than the real on-screen
    window: this relaunches via `pythonw.exe`, which never allocates a
    console in the first place. Nothing to hide, nothing to get wrong.

    Only for a *source* checkout (`start.bat`/`start-desktop.bat`): the
    packaged installer's PyInstaller build already sets `console=False`, so
    `_get_console_hwnd()` returns None there and this whole question never
    comes up. `already_relaunched` is this function's own recursion guard, 
    the relaunched pythonw.exe process runs this same code path again with
    `--hidden-relaunch` set, and must not try to relaunch itself forever.

    Returns the spawned `Popen` on success (the caller's job is to exit
    right after: see `RELAUNCHED_HIDDEN_EXIT_CODE`), or None to mean
    "carry on in this process", the platform is wrong, the preference asks
    for the console to stay visible, this already *is* the relaunched
    process, or spawning failed for a reason worth falling back from rather
    than crashing the launcher over.
    """
    if (
        sys.platform != "win32"
        or getattr(sys, "frozen", False)
        or show_on_startup
        or already_relaunched
    ):
        return None
    process = _spawn_desktop(hidden=True)
    if process is None:
        logger.warning(
            "falling back to hiding the console window instead of never creating one"
        )
    return process


#: Seconds an exit may take before the process is ended anyway, under the 15 s a new launch waits for one that
#: says it is closing. None (the default) arms nothing: only the program's own entry sets it, never a test run.
EXIT_DEADLINE: float | None = None


def _arm_exit_deadline() -> None:
    """A step of the way out that hangs must not leave the app running (L-general-10840): after
    `EXIT_DEADLINE` every thread's stack is logged, so the step can be found, and the process ends."""
    if EXIT_DEADLINE is None:
        return
    import threading

    from .core import jobs

    def end() -> None:
        import traceback

        names = {thread.ident: thread.name for thread in threading.enumerate()}
        stacks = "".join(f"--- {names.get(ident, ident)}\n{''.join(traceback.format_stack(frame))}"
                         for ident, frame in sys._current_frames().items())
        logger.warning("still running %.0f s after closing began, ending now\n%s", EXIT_DEADLINE, stacks)
        _leave()

    jobs.timer(EXIT_DEADLINE, end)


def _stop_background_work() -> None:
    """Stop every background job before an exit that skips the normal one.

    `os._exit` and `os.execv` both replace or end this process immediately:
    no `finally`, no atexit, no uvicorn shutdown, and so no lifespan handler.
    The server's own lifespan calls `jobs.stop_all()` for the graceful
    paths (`/shutdown`, Ctrl+C); this is the same call for the two paths that
    are deliberately abrupt.

    Never raises and never blocks for long: the process is going away, and a
    Quit button that hangs is worse than a stray subprocess.

    The notebook's lock says "closing" first: until `_leave` ends the process
    its port is still held, and a launch in between waits for it.
    """
    try:
        from tessellate.core import instance_lock

        instance_lock.mark_closing()
    except Exception as exc:  # noqa: BLE001  # best effort on the way out
        logger.warning("couldn't mark the instance lock as closing: %s", exc)
    _arm_exit_deadline()
    # The corner companion's window goes first, and the quick capture's: a hidden second window would
    # keep the web view's loop from ending, and it must not be shown by the
    # main window's own hide on the way out.
    from tessellate.core import capture_window, desk_companion

    desk_companion.shutdown()
    capture_window.shutdown()
    try:
        from tessellate.core import background, jobs

        background.stop_all()
        jobs.stop_all()
    except Exception as exc:  # noqa: BLE001  # best effort on the way out
        logger.warning("couldn't stop background work before exiting: %s", exc)
    empty_the_log()


def empty_the_log() -> None:
    """A private note's words from before its seal may still be in the write-ahead log, and an abrupt exit runs no
    lifespan to fold it in. A short wait for a read that is open (`log_emptier.QUIT_WAIT`)."""
    try:
        from tessellate.core import deps, log_emptier

        if (db := deps.peek_db()) is not None:
            log_emptier.at_quit(db.engine)
    except Exception as exc:  # noqa: BLE001  # best effort on the way out
        logger.warning("couldn't empty the write-ahead log before exiting: %s", exc)


def _leave() -> None:
    """End this process now: the lock goes, then the port with the process.

    Never a plain return. Python's own shutdown joins every worker thread first,
    which kept a closed window's process, silent and holding its port, for several
    seconds (seen on a hosted Windows machine, 2026-12-26). The lock is
    released here because `os._exit` skips every `finally`: left behind, it names
    a dead pid, which Windows soon gives to something else.
    """
    try:
        from tessellate.core import instance_lock

        instance_lock.release()
    except Exception as exc:  # noqa: BLE001  # best effort on the way out
        logger.warning("couldn't release the instance lock before exiting: %s", exc)
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.flush()
        except (AttributeError, OSError, ValueError):
            pass  # no console, or its other end has gone
    os._exit(0)


def _webview2_runtime_missing() -> bool:
    """True only when this is Windows and the WebView2 Runtime is provably
    absent. Everything else (not Windows, the registry check itself failing,
    an unexpected shape) answers False: this exists to turn one specific
    silent failure into a clear message, never to add a new way to refuse to
    start.

    **Why this exists, not verified against a real machine** (the owner,
    2026-09-21, testing the packaged .exe: "this graphic doesnt show").
    Read from the code rather than reproduced: pywebview's Windows backend is
    WebView2 (edgechromium), and the loader DLL this build already bundles
    (WebView2Loader.dll, visible in the packaging log) only talks to the
    system-wide WebView2 Runtime; it does not carry the runtime itself. Most
    Windows 10/11 machines have it as a Windows Update component, but a clean
    image, a minimal Windows Server, or an old LTSC build may not, and
    pywebview's failure mode when it is missing ranges from an exception this
    launcher never sees (the frozen build hides its console) to a legacy
    engine that cannot render the inline SVG mark or the flexbox layout
    `_LOADING_HTML` uses, which is exactly "the graphic doesn't show" with
    nothing in any log to say why.

    Detected the way Microsoft's own docs recommend: the Evergreen Runtime
    registers its version under this registry key, one of a 32-bit and a
    64-bit location depending on the machine, and a present, non-empty `pv`
    value is the runtime being installed and current.
    https://learn.microsoft.com/microsoft-edge/webview2/concepts/distribution
    """
    if sys.platform != "win32":
        return False
    try:
        import winreg

        client_id = "{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}"
        # Not raw strings: a raw string cannot end in a single backslash,
        # which the client id's own leading brace made tempting to reach for.
        for hive, subkey in (
            (
                winreg.HKEY_LOCAL_MACHINE,
                "SOFTWARE\\WOW6432Node\\Microsoft\\EdgeUpdate\\Clients\\" + client_id,
            ),
            (
                winreg.HKEY_LOCAL_MACHINE,
                "SOFTWARE\\Microsoft\\EdgeUpdate\\Clients\\" + client_id,
            ),
            (
                winreg.HKEY_CURRENT_USER,
                "SOFTWARE\\Microsoft\\EdgeUpdate\\Clients\\" + client_id,
            ),
        ):
            try:
                with winreg.OpenKey(hive, subkey) as key:
                    version, _ = winreg.QueryValueEx(key, "pv")
                    # Microsoft's page: a `pv` of "0.0.0.0" is an uninstalled
                    # runtime whose key was left behind, like an empty one.
                    if str(version).strip() not in ("", "0.0.0.0"):
                        return False
            except OSError:
                continue
        return True
    except Exception as exc:  # noqa: BLE001 - a failed check must never block the app
        logger.debug("WebView2 Runtime detection did not run: %s", exc, exc_info=True)
        return False


def message_box(message: str) -> None:
    """A native message box: for what has to be said before there is a window to say it in."""
    try:
        import ctypes

        ctypes.windll.user32.MessageBoxW(0, message, "Tessellate", 0x30)  # MB_ICONWARNING
    except Exception as exc:  # noqa: BLE001
        logger.warning("could not show a message box: %s", exc)


def _warn_webview2_missing() -> None:
    """A native message box, since the thing it is reporting is the absence
    of the only rendering surface this launcher has. `ShellExecuteW` opens
    the official installer page in whatever browser is default; both calls
    are best-effort, because a launcher that crashes while explaining a
    problem has made the problem worse, not explained it.
    """
    message = (
        "Tessellate needs the Microsoft Edge WebView2 Runtime to show its "
        "window, and this computer does not have it installed.\n\n"
        "Opening the Microsoft installer page now. Run the installer, then "
        "start Tessellate again."
    )
    message_box(message)
    try:
        import ctypes

        ctypes.windll.shell32.ShellExecuteW(
            None,
            "open",
            "https://developer.microsoft.com/microsoft-edge/webview2/",
            None,
            None,
            1,
        )
    except Exception as exc:  # noqa: BLE001
        logger.warning("could not open the WebView2 download page: %s", exc)


def _app_icon_path() -> Path:
    # The app icon: replaces the default Python snake in the taskbar and
    # title bar. Two levels up from src/tessellate/__main__.py lands at the
    # repo root; frontend/icon.ico sits there. A PyInstaller build has no
    # "two levels up", everything bundled lands directly under the
    # extraction root with the `src/` layer gone, same reasoning and same
    # fix as FRONTEND_DIR in api/app.py. The ICO contains a 512px PNG entry,
    # which pywebview on Windows and WebKit on macOS both accept. None is a
    # valid fallback: a missing file never blocks the window.
    #
    # Linux gets the plain PNG instead: GTK's icon loading goes through
    # GdkPixbuf, and unlike Windows/macOS this was never actually run
    # against a Linux desktop to confirm ICO decodes there, icon-512.png
    # is the one format every platform this app now ships on is known to
    # accept, so there's no reason to gamble on the untested one for a
    # cosmetic detail.
    if getattr(sys, "frozen", False):
        _frontend_dir = Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent)) / "frontend"
    else:
        _frontend_dir = Path(__file__).resolve().parents[2] / "frontend"
    return _frontend_dir / ("icon-512.png" if sys.platform.startswith("linux") else "icon.ico")


def _set_windows_app_id() -> None:
    """Best-effort taskbar identity; never blocks the window."""
    if sys.platform == "win32":
        try:
            import ctypes
            # Setting a custom AppUserModelID tells Windows this is a distinct app,
            # decoupling the taskbar icon from the Python executable's default snake.
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(
                "memorymap.desktop.app.1"
            )
        except Exception as exc:
            # Best-effort cosmetic fix: a wrong or missing taskbar icon is not
            # worth blocking the window over, so this must never crash the
            # launcher. But CodeQL is right that a silent `except: pass` here
            # hides a real failure mode too: an unexpected `ctypes.windll`
            # shape (a Windows build this wasn't tested against) would fail
            # every time with no way to tell a cosmetic no-op from a bug.
            # Logged, not swallowed.
            logger.warning("could not set the Windows AppUserModelID: %s", exc, exc_info=True)
