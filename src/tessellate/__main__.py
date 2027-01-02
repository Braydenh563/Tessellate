"""Start the app.

  python -m tessellate             → server at http://localhost:8000
  python -m tessellate --desktop   → the same app in its own window
                                    (needs the optional pywebview:
                                     pip install pywebview)
"""

import argparse
import json
import logging
import os
import sys
import threading
import time
import warnings
from pathlib import Path

from tessellate.core import desktop_entry, startup_status
from tessellate.launcher_loading import _loading_html

#: Names other modules read from here; they live in `launcher_loading` now.
from tessellate.launcher_loading import (
    _LOADING_HTML,
    _colour_loading_page,
)
from tessellate import launcher_background
from tessellate.launcher_relaunch import (  # noqa: F401  (re-exported: callers and tests read them here)
    _app_icon_path,
    _leave,
    _maybe_relaunch_hidden,
    _relaunch_argv,
    _set_windows_app_id,
    _spawn_desktop,
    _spawn_detached,
    _stop_background_work,
    _wait_for_exit,
    _warn_webview2_missing,
    message_box,
    _webview2_runtime_missing,
    restart_in_console_mode,
)
from tessellate.launcher_tools import (  # noqa: F401  (re-exported: callers and tests read them here)
    _apply_console_visibility,
    _close_bootloader_splash,
    _close_launch_splash,
    _console_window_targets,
    _export_markdown,
    _password_exists,
    _repair_install,
    _reset_password,
    _run_mcp,
    _splash_status,
    _start_frozen_splash,
    _window_class_name,
)
from tessellate.core.window_fit import (
    WINDOW_MEMORY as _WINDOW_MEMORY,
    reassert_window_state as _reassert_window_state,
    track_window_state as _track_window_state,
)

logger = logging.getLogger("tessellate.launcher")

desktop_entry.register(sys.modules[__name__])


# Kept here, not in launcher_relaunch: tests patch `__main__.restart_in_console_mode`
# and this is the caller that must see it.
def restart_app() -> bool:
    """Settings' Restart, in every way the app runs (INBOX 872).

    It used to work only in the desktop app on Windows, and there it raced:
    the new process started while this one still answered, read the notebook
    as open, handed off to it and closed, and then this one exited, so the
    restart ended with nothing running or a long wait. Now the new process is
    told this pid (`--restart-after`) and waits for it to be gone first.
    The desktop app on Windows keeps its console choice; every other launch
    (browser or desktop, any system, source or packaged) restarts as it was
    started. False when no new copy could be started: this one keeps running.
    """
    if os.getenv("TESSELLATE_DESKTOP") == "1" and sys.platform == "win32":
        from tessellate.core.config import ConfigManager

        show = bool(ConfigManager().get_preference("show_console_on_startup", True))
        return restart_in_console_mode(not show)
    if _spawn_detached(_relaunch_argv()) is None:
        return False
    _stop_background_work()
    _leave()
    return True  # unreachable: _leave() never returns

#: Re-exported: tests read them as `__main__._LOADING_HTML`.
__all__ = [
    "_LOADING_HTML",
    "_WINDOW_MEMORY",
    "_colour_loading_page",
]

# **A packaged build writes no bytecode into its own folder.** The bundle's
# modules are precompiled, but Alembic runs `migrations/env.py` and every
# revision from the files beside the exe, and the frozen interpreter cached
# each one in `_internal\migrations\__pycache__` (measured on a build of the
# Windows spec, on the first start with a working alembic.ini). The
# uninstaller removes only what it installed, so the install folder outlived
# every uninstall; and a per-machine install folder is not writable anyway.
if getattr(sys, "frozen", False):
    sys.dont_write_bytecode = True

HOST = "127.0.0.1"  # local only: this is a private app

#: Left in the webview profile once the desktop window has been through
#: `origin-bridge.html` (the carry-over from 127.0.0.1 to localhost).
_ORIGIN_MOVED = "origin-moved"

#: Per-port verdict of `_localhost_works`, so one launch probes once and logs once.
_LOCALHOST_VERDICT: dict[object, bool] = {}


def _loopback_dial(name: str, port: int) -> tuple[str, str]:
    """(the IPv4 loopback address `name` resolves to, "") or ("", why not)."""
    import ipaddress
    import socket

    try:
        addrs = {info[4][0] for info in socket.getaddrinfo(name, port, proto=socket.IPPROTO_TCP)}
    except (OSError, ValueError) as error:
        return "", f"{name} does not resolve ({error})"
    # IPv4 only: the server binds it, and Windows tries ::1 first, where a refused connect takes 2 s (owner log, v0.8.0).
    dial = next((a for a in sorted(addrs) if ":" not in a), "")
    if not addrs or not all(ipaddress.ip_address(a.split("%")[0]).is_loopback for a in addrs):
        return "", f"{name} resolves to {sorted(addrs)}, not loopback"
    return dial, "" if dial else f"{name} resolves to {sorted(addrs)}, no IPv4 loopback"


def _health_failure(dial: str, name: str, port: int) -> str:
    import http.client
    from contextlib import closing

    try:
        with closing(http.client.HTTPConnection(dial, port, timeout=2)) as conn:
            conn.request("GET", "/health", headers={"Host": f"{name}:{port}"})
            status = conn.getresponse().status
        return "" if status == 200 else f"{name} /health answered {status}"
    except (OSError, ValueError, http.client.HTTPException) as error:
        return f"{name} /health failed ({error})"


def _localhost_works(port: int, name: str = "localhost") -> bool:
    """True when `name` (`localhost`, or the default `tessellate.localhost`) is loopback only and this
    server answers there; some machines map it elsewhere or cannot resolve it. Logs why not."""
    key = port if name == "localhost" else (name, port)
    if key not in _LOCALHOST_VERDICT:
        dial, why = _loopback_dial(name, port)
        why = why or _health_failure(dial, name, port)
        if why:
            logger.warning("Not opening %s: %s", name, why)
        _LOCALHOST_VERDICT[key] = not why
    return _LOCALHOST_VERDICT[key]


def window_host(port: int | None = None) -> str:
    """The name every page for this computer opens at (window, Open in browser,
    capture hotkey, tray, printed addresses): `localhost`, not the bind address.
    Windows Hello (WebAuthn) refuses an IP address as an RP id (owner decision,
    HANDOVER "Hello origin", 2026-11-10); the server still binds `HOST` only.
    A chosen name (`TESSELLATE_LOCAL_NAME`, Settings) wins; else `tessellate.localhost` (L-general-996),
    checked once with a `port` (`_localhost_works`), then `localhost`, then `HOST` for that launch:
    127.0.0.1 is only ever this automatic fallback, never a setting."""
    from tessellate.core import netbind
    from tessellate.core.config import resolved_data_dir

    netbind.load_address_prefs_file(resolved_data_dir())  # the name Settings saved
    chosen = netbind.configured_local_name()
    name = chosen or netbind.local_name()
    if chosen or port is None or _localhost_works(port, name):
        return name
    return "localhost" if _localhost_works(port) else HOST


def _window_url(port: int) -> str:
    """The desktop window's address. The first time (no marker in the webview
    profile) it is the bridge page on 127.0.0.1, which hands the saved settings
    of that origin over to `window_host()` and goes on to the app; after that
    it is the app. The marker is written here, so a failed carry-over is not
    retried on every launch (the settings then start from their defaults)."""
    host = window_host(port)
    plain = f"http://{host}:{port}"
    if host == HOST:
        return plain  # fallback launch: nothing to carry over to
    from tessellate.core.config import resolved_data_dir
    try:
        marker = resolved_data_dir() / "webview" / _ORIGIN_MOVED
        if marker.exists():
            return plain
        marker.parent.mkdir(parents=True, exist_ok=True)
        marker.write_text("1", encoding="utf-8")
    except OSError:
        return plain
    return f"http://{HOST}:{port}/origin-bridge.html?to={host}"


def _entry_url(url: str, lock=None, capture: bool = False) -> str:  # noqa: ANN001
    """`url` with what shows the app that its page is on this computer (core/launch_proof.py): tickets of this
    process's own server, or of the running copy whose `instance.lock` is `lock`."""
    from tessellate.core import instance_lock, launch_proof

    if lock is None:
        return launch_proof.entry(url, launch_proof.ticket, capture)
    asked = iter(instance_lock.request_tickets(lock))
    return launch_proof.entry(url, lambda: next(asked, ""), capture)


def _handoff_url(url: str) -> str:
    """Marked `from=loading`: no second splash in other colours (theme-boot.js, 2026-12-13)."""
    return url + ("&" if "?" in url else "?") + "from=loading"


# Read once, at import, so every reader in this module sees one value even
# if the environment changes underneath a running process. Kept as a
# module-level name (rather than a call at each use) because that is what
# tests/test_desktop_launcher.py monkeypatches to point the desktop paths at
# a scratch port.
_port_from_env = launcher_background.port_from_env
PORT = _port_from_env()


# start.bat's own console window (the one visible when start-desktop.bat is
# double-clicked) blocks synchronously on this process, then falls through to
# an "app has stopped" message and `pause`, a keypress prompt that would
# leave that window sitting on screen indefinitely. This exit code is the
# signal back to the batch file that a "User view" relaunch already handed
# the app off to a separate, console-less process and it should close itself
# immediately instead: see the errorlevel check in start.bat.
RELAUNCHED_HIDDEN_EXIT_CODE = 42


def _ensure_std_streams() -> None:
    """A windowed (no console) PyInstaller build starts with `sys.stdout` and
    `sys.stderr` set to None. uvicorn's default log formatter asks
    `sys.stderr.isatty()` while `dictConfig` builds it, so the packaged app
    died at start with "Unable to configure formatter 'default'" before it
    had bound a port, and a person who had auto-updated into that build could
    not open the app at all (reported 2026-09-14 with two photographs of the
    dialog, INBOX 251). Both streams are routed to a log file under the data
    dir, so uvicorn, any `print`, and any traceback have somewhere to go; the
    null device is the fallback when the data dir cannot be written."""
    if sys.stdout is not None and sys.stderr is not None:
        return
    stream = None
    try:
        from tessellate.core.config import resolved_data_dir

        log_dir = resolved_data_dir() / "logs"
        log_dir.mkdir(parents=True, exist_ok=True)
        stream = open(log_dir / "desktop-stdio.log", "a", encoding="utf-8", buffering=1)  # noqa: SIM115
    except OSError:
        stream = open(os.devnull, "w", encoding="utf-8")  # noqa: SIM115
    if sys.stdout is None:
        sys.stdout = stream
    if sys.stderr is None:
        sys.stderr = stream


def _run_server() -> None:
    """Serve the app, on this thread, until the process ends.

    **uvicorn and `create_app` are imported here rather than at the top of
    this file**, and that is a startup measurement, not a style preference.
    Importing this module used to pull in `tessellate.api.app`, and with it
    FastAPI, SQLAlchemy, the model manager and the embeddings module: 1.20s of
    the 1.21s it took to import this file at all, measured with `-X importtime`
    on a warm cache on Linux. Every one of those seconds was spent *before*
    `main()` had parsed a flag, so on `--desktop` it was spent before
    `webview.create_window` could put anything on screen. A packaged Windows
    build pays it worse: the imports come off disk through whatever is
    scanning them, and the person is looking at nothing at all, because that
    build has no console either ("the splash wasnt appearing on the packaged
    windows launcher").

    The desktop path does still need all of this, but it needs it on the
    server thread, which `_run_desktop` starts *after* the window is up. So
    the cost has not gone anywhere; it has moved behind the window it was
    delaying.
    """
    _ensure_std_streams()
    startup_status.set_phase(startup_status.LOADING)
    from tessellate.core import gcpace

    gcpace.begin()
    import uvicorn

    from tessellate.api.app import create_app
    from tessellate.core import deps, first_password, launch_proof, netbind

    launch_proof.take_carried()
    app = create_app()
    # LAN mode (core/netbind.py): a second, HTTPS listener on every interface
    # only when "Allow other devices on this network" was turned on with the
    # password (`_serve_with_lan`). This computer always has plain http on
    # HOST:PORT, which everything else in this file talks to.
    config = deps.get_config()
    netbind.apply_address_prefs(config)  # the short name and domains Settings saved
    #: Docker (Brief 40): TESSELLATE_BIND names a non-loopback address, and
    #: TESSELLATE_FIRST_PASSWORD seeds the password a fresh container has no
    #: console to type. Both unset is the ordinary launch, unchanged.
    first_password.seed(deps.get_db(), first_password.take_from_env())
    has_password = _password_exists(deps.get_db())
    env_bind = netbind.env_bind()
    if env_bind != HOST:
        netbind.set_explicit_bind(True)
        netbind.set_current(env_bind)
        logger.info("Listening on %s:%s (TESSELLATE_BIND).", env_bind, PORT)
        uvicorn.run(app, host=env_bind, port=PORT, log_level="info")
        _stop_lingering_worker_threads()
        return
    if netbind.lan_enabled(config) and not has_password:
        # SEC-01: never an open notebook on the network. The switch stays as
        # it is; the network opens once a password is set (core/lanlive.py
        # reads both every few seconds).
        logger.warning(
            "Other devices on this network are not let in until a password is set: "
            "listening on this computer only."
        )
    netbind.set_current(HOST)
    _serve_with_lan(uvicorn, app, config)
    # **The process used to sit here for 5 to 9 seconds after "Finished
    # server process" was already logged** (INBOX 423i). Every synchronous
    # route in this app (almost all of them: `def`, not `async def`) is run
    # by Starlette through `anyio.to_thread.run_sync`, which hands the call
    # to a small pool of "AnyIO worker thread" objects it keeps warm. Each
    # one is meant to stop itself once the server's own root asyncio task
    # finishes (`root_task.add_done_callback(worker.stop, ...)`,
    # anyio/_backends/_asyncio.py), but that callback is scheduled on the
    # event loop for its *next* iteration, and `uvicorn.run()` can tear the
    # loop down before that iteration ever runs. A worker left over that way
    # is not a daemon thread (nothing in anyio asks for one), so Python's own
    # interpreter shutdown, which joins every non-daemon thread before the
    # process can actually exit, sits waiting on it, measured here at 1.8 to
    # 4.6 seconds depending on how much of anyio's `MAX_IDLE_TIME` window had
    # already passed.
    #
    # There is no way to make an already-started thread a daemon (`Thread.
    # daemon = True` raises once `.start()` has run), so this asks each
    # leftover worker to stop the same way anyio's own done-callback would
    # have: its `.stop()` puts a sentinel on its queue, which is a few
    # microseconds of work, not a wait. `join(1.0)` bounds this function's
    # own worst case rather than trusting that to be instant everywhere.
    _stop_lingering_worker_threads()


#: The loggers whose INFO lines say what the LAN port did: opened, closed,
#: dropped a connection, a handshake that failed. The root logger feeds only
#: the in-app log viewer, so without this they never reached the terminal or
#: a launcher's log file, and a reset connection could not be traced (L133 LAN row).
LAN_LOGGERS = ("tessellate.core.lanserve", "tessellate.core.lanlive", "tessellate.core.lantrust")


def _lan_logs_to_terminal() -> None:
    for name in LAN_LOGGERS:
        logger = logging.getLogger(name)
        if not any(getattr(h, "_tessellate_lan", False) for h in logger.handlers):
            handler = logging.StreamHandler(sys.stderr)
            handler.setFormatter(logging.Formatter("%(levelname)s:     %(message)s"))
            handler._tessellate_lan = True  # noqa: SLF001
            logger.addHandler(handler)
        logger.setLevel(logging.INFO)


def _serve_with_lan(uvicorn, app, config) -> None:  # noqa: ANN001
    """Plain http on loopback as always, and LAN mode beside it, live.

    The owner, 2026-10-05: "Yes, self-signed HTTPS" (WORLD_CLASS_PLAN 12,
    "Decisions made"; SEC-08). This computer keeps `http://127.0.0.1:PORT`,
    which the launcher's health checks, the desktop window and every saved
    tab use, and a browser treats as trustworthy anyway. Other devices get
    TLS on `netbind.lan_port(PORT)` from a second server in the same event
    loop, because one socket cannot speak both and a wildcard bind beside a
    loopback bind on the same port conflicts on Linux.

    INBOX 900: that second server is started and stopped while the app runs
    (core/lanlive.py `supervise`), whenever the switch is turned on or off,
    so neither direction needs a restart. With the switch off it costs one
    coroutine that looks every two seconds.
    """
    import asyncio

    from tessellate.core import deps, lanlive, netbind

    local = uvicorn.Server(uvicorn.Config(app, host=HOST, port=PORT, log_level="info"))
    _lan_logs_to_terminal()
    listener = lanlive.Listener(uvicorn, app, config, local_port=PORT)

    def wanted() -> bool:
        return netbind.lan_enabled(config) and _password_exists(deps.get_db())

    async def serve_both() -> None:
        first = asyncio.ensure_future(local.serve())
        while not local.started and not first.done():
            await asyncio.sleep(0.05)
        if first.done():
            #: Done already, so its result is ready: re-raise whatever stopped
            #: the local server rather than open the network.
            first.result()
            return
        second = asyncio.ensure_future(
            lanlive.supervise(listener, wanted=wanted, should_exit=lambda: local.should_exit)
        )
        #: The loopback server decides when the app ends; a LAN failure
        #: never takes this computer's own window down with it.
        await asyncio.gather(first, return_exceptions=True)
        local.should_exit = True
        results = await asyncio.gather(second, return_exceptions=True)
        if isinstance(results[0], BaseException):
            logger.warning("Other devices: LAN mode ended with an error: %s", results[0])
        if not first.cancelled():
            first.result()  # whatever stopped the loopback server, as before

    try:
        asyncio.run(serve_both())
    except KeyboardInterrupt:
        logger.debug("server stopped by Ctrl+C")
    finally:
        netbind.set_lan_port(None)


def _stop_lingering_worker_threads(timeout: float = 1.0) -> None:
    """Ask every still-alive `anyio` thread-pool worker to stop, and wait at
    most `timeout` for them, instead of leaving Python's interpreter
    shutdown to join them with no timeout at all (see `_run_server`).

    Matched by class, not merely by "any non-daemon thread": a thread this
    app does not recognise is left alone rather than told to stop by a
    method it may not have, or one whose name means something else.
    `getattr(..., "stop", None)` is the extra caution on top of that: an
    anyio release that renames or removes the method should make this a
    silent no-op (the 5 to 9 second wait comes back, not a crash on quit),
    never an `AttributeError` in the middle of shutting down.
    """
    candidates = [
        thread
        for thread in threading.enumerate()
        if thread is not threading.main_thread()
        and not thread.daemon
        and thread.is_alive()
        and type(thread).__module__ == "anyio._backends._asyncio"
        and type(thread).__name__ == "WorkerThread"
    ]
    if not candidates:
        return
    for thread in candidates:
        stop = getattr(thread, "stop", None)
        if callable(stop):
            try:
                stop()
            except Exception:  # noqa: BLE001 - best-effort, the join below still bounds the wait
                logger.debug("couldn't ask %s to stop", thread.name, exc_info=True)
    deadline = time.monotonic() + max(0.0, timeout)
    for thread in candidates:
        thread.join(max(0.0, deadline - time.monotonic()))


def _wait_for_server(timeout: float = 20.0) -> bool:
    """Poll until uvicorn is actually accepting connections on HOST:PORT,
    instead of guessing a fixed delay before pointing the window at it.

    `create_app()` (singleton init, embeddings warmup, etc.) runs
    synchronously on the server thread BEFORE uvicorn binds its listening
    socket: so this genuinely waits for the app to be ready, not merely
    for a thread to have started. Reported directly: the desktop window
    "sits on a black screen for a while before loading in", which a flat
    `sleep(1.0)` fully explains on a cold start (first run, heavier
    startup work, a slower machine) that takes longer than a second, the
    window opened and tried to load the page before anything was
    listening, with nothing to make it retry. Bounded, so a server that
    genuinely fails to start doesn't hang the launcher forever, the window
    still opens either way; this only affects when it opens relative to the
    server being ready to answer it.
    """
    import socket

    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            with socket.create_connection((HOST, PORT), timeout=0.5):
                return True
        except OSError:
            time.sleep(0.05)
    return False


def _push_status_to_window(window, text: str) -> None:
    """Best-effort `window.__mmSetStatus(text, pct)` call: see
    _LOADING_HTML. Must never raise: this runs from the same background
    thread that still has to start the real server and swap the window's
    URL, and a closed/destroyed window (someone quit during startup) or an
    unexpected pywebview version is a reason to skip a cosmetic update, not
    to crash the launcher before it gets to actually starting the app.
    """

    behind = json.dumps(startup_status.finished(text))
    try:
        window.evaluate_js(f"window.__mmSetStatus && window.__mmSetStatus({json.dumps(text)}, {behind})")
    except Exception as exc:
        logger.debug("couldn't update the loading window: %s", exc, exc_info=True)


def _mark_start_step_done(window) -> None:
    """Best-effort `window.__mmSetDone()`: see `_LOADING_HTML`.

    Wrapped exactly like `_push_status_to_window` for the same reason, this
    runs on the background thread that still has to swap the window over to
    the real app, and a window someone closed during startup must not be
    able to stop that.
    """
    try:
        window.evaluate_js(
            "window.__mmSetDone && window.__mmSetDone('Ready')"
        )
    except Exception as exc:
        logger.debug("couldn't tick the last step in the loading window: %s", exc, exc_info=True)


def _port_holder(port: int) -> str:
    """Who has `port` on HOST: "free", "memorymap" (another copy of this
    app on this launch's data directory, which answers `/health` with its
    name and `/instance` with the folder) or "other" (anything else, a
    Tessellate on a different data directory included).

    A bind first, not a connect: on Windows a connect to a closed local port
    is retried for about two seconds before it is refused, and this runs on
    every launch. A port that cannot be bound but does not answer (a socket
    in TIME_WAIT, say) counts as free, since uvicorn's own bind, which sets
    SO_REUSEADDR, will manage where this plain one did not.
    """
    import socket

    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
            probe.bind((HOST, port))
        return "free"
    except OSError:
        pass

    from tessellate.core.netbind import loopback_opener

    try:
        with loopback_opener().open(f"http://{HOST}:{port}/health", timeout=2) as response:
            body = json.loads(response.read(4096).decode("utf-8", "replace"))
    except (OSError, ValueError):
        try:
            with socket.create_connection((HOST, port), timeout=0.5):
                return "other"
        except OSError:
            return "free"
    from tessellate.core.instance_lock import APP_NAMES

    if isinstance(body, dict) and body.get("app") in APP_NAMES:
        return "memorymap" if _serves_this_notebook(port) else "other"
    return "other"


def _serves_this_notebook(port: int) -> bool:
    """Whether the Tessellate on `port` serves *this* launch's data directory
    (WORLD_CLASS 423 g). `/health` only carries the app's name, so a second
    copy pointed at a different folder used to be taken for this one and the
    window opened onto the wrong notebook. `/instance` reports a hash of the
    resolved folder (lower-cased on Windows). A server too old to have the
    route says nothing, and is still given the benefit of the doubt, which is
    what every launch did before."""
    from tessellate.core import instance_lock
    from tessellate.core.config import resolved_data_dir

    theirs = instance_lock.served_data_dir_id(port, HOST)
    if theirs is None:
        return True
    return theirs == instance_lock.data_dir_id(resolved_data_dir())


def _desktop_port() -> int:
    """The port the desktop window's server should use: `PORT`, unless
    another program already has it.

    **Why.** The window waits for *something* to answer on the port and then
    opens it. Port 8000 is the default of half the development servers in
    existence, and with one of them running, the Tessellate window opened that
    program's page, with the Tessellate server failing to bind behind it and
    nothing on screen saying so. Another copy of this app on the port is
    left alone: a second launch opening a window onto the first copy's
    server is what a second double-click has always done.

    The next free port up is used instead, the same one on every launch while
    the other program keeps 8000, because the window's saved settings belong
    to one address (`http://127.0.0.1:<port>`): a different port each launch
    would be a signed-out window with the default theme each time.
    """
    if _port_holder(PORT) != "other":
        return PORT
    for candidate in range(PORT + 1, min(PORT + 51, 65536)):
        if _port_holder(candidate) == "free":
            logger.warning(
                "port %s belongs to another program; using %s instead", PORT, candidate
            )
            return candidate
    return PORT


def _wait_for_server_with_progress(window, timeout: float = 180.0) -> bool:
    """Same poll `_wait_for_server` does, plus pushing `startup_status`'s
    current phase to the loading window whenever it changes, see that
    module's own docstring for why this can read it directly rather than
    over HTTP. The clock starts again with every phase, so the first start
    after an update may take as long as its changes to a big notebook do: it
    used to be called a failure at 45 seconds while it was still working. A
    start that really stops says so itself (`_serve_for_window`), at once.
    """
    import socket

    last_shown = None
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        phase = startup_status.get_phase()
        if phase != last_shown:
            _push_status_to_window(window, phase)
            last_shown = phase
            deadline = time.monotonic() + timeout
        if startup_status.get_failure():
            return False
        try:
            with socket.create_connection((HOST, PORT), timeout=0.5):
                return True
        except OSError:
            time.sleep(0.1)
    return False


def _claim_notebook() -> None:
    """Choose the server's port and write `instance.lock`, before any window.

    **Why here.** The claim used to be made in `_boot_and_swap`, after the
    window was on screen and the server thread was about to start: a second
    double-click inside that gap read "no lock" and started a second server
    on the same SQLite file (the very thing the lock exists to stop). The
    check in `_run_desktop` and this claim now have only the relaunch
    decision and the WebView2 probe between them, both without a window or
    an import of the app. A copy that arrives in the remaining gap sees the
    lock as "starting" (live pid, silent port) and waits for it.
    """
    global PORT
    from tessellate.core import instance_lock, running_copies
    from tessellate.core.config import resolved_data_dir

    _folder_or_exit()
    PORT = _desktop_port()
    os.environ["TESSELLATE_PORT"] = str(PORT)
    instance_lock.claim(resolved_data_dir(), PORT)
    running_copies.prune_in_background()


def _boot_and_swap(window) -> None:
    """Runs on pywebview's own post-start background thread (`func=` below)
    once the loading window is already on screen. Starts the real server,
    narrates `startup_status`'s phases onto it while that happens, then
    swaps the same window over to the real app, or, if the server never
    comes up, leaves a plain-language error in place of an indefinite spinner.

    A separate window was considered and rejected: pywebview's
    `window.load_url()` retargets an *existing* window, so this is one
    window's whole lifecycle rather than opening a second one and tearing
    down the first: simpler, and no flicker from a close/reopen.
    """
    _close_launch_splash()  # idempotent backstop if the shown event never fired
    os.environ["TESSELLATE_DESKTOP"] = "1"
    # The port was chosen and the lock claimed by `_claim_notebook`, before
    # this window existed; the focus handler is how a second launch brings
    # *this* window forward instead of starting a second server on the same
    # data directory. Released by `_run_desktop` once the window is really
    # gone.
    from tessellate.core import instance_lock

    from tessellate.core import jobs

    #: On a thread of its own: bringing it forward waits for the page, and a second launch that hears nothing for
    #: three seconds opens a second window (seen on a hosted Windows machine, 2026-12-26).
    instance_lock.set_focus_handler(lambda: jobs.thread("bring-forward", lambda: _bring_forward(window)))
    jobs.thread("desktop-server", _serve_for_window)
    if _wait_for_server_with_progress(window):
        # Tick the step this process owns *before* the swap: after it this page
        # no longer exists. The socket answered, so the step is genuinely over;
        # it is the difference between a list that ends finished and one that
        # ends on four of five. Swapped immediately: a quarter-second hold was
        # removed at the owner's request ("remove the delay on the other splash
        # loading screen in the main window"), and a 1.5s sleep for packaged
        # builds only made every launch slower; the list a person watches finish
        # is the launcher's (`scripts/splash.ps1`) or the bootloader's
        # (`_close_bootloader_splash`), never this page.
        _mark_start_step_done(window)
        window.load_url(_entry_url(_handoff_url(_window_url(PORT))))
        if launcher_background.window_shown(window):
            _focus_window(window)
    else:
        _say_start_failed(window)


#: Said when a package or a file of the app is missing; the next start looks again (scripts/ready.py).
APP_BROKEN = "Part of Tessellate could not be loaded. Close it and start it again: it puts missing parts back by itself."


def _app_broken(exc: ImportError) -> str:
    """The start scripts no longer load the whole app to see if it loads, so a copy that cannot is noted here."""
    logger.error("the app could not be loaded", exc_info=exc)
    if sys.prefix != sys.base_prefix:
        try:
            (Path(sys.prefix) / ".mm_failed").touch()
        except OSError:
            logger.warning("could not leave the note that asks the next start for a repair", exc_info=True)
    return APP_BROKEN


def _serve_for_window() -> None:
    """`_run_server` on the window's thread: a start that ends in an error is said in the window at once."""
    try:
        _run_server()
    except ImportError as exc:
        startup_status.fail(_app_broken(exc))
    except Exception:
        logger.exception("the app did not start")
        if not startup_status.get_failure():
            startup_status.fail("Tessellate did not start. Check the logs, then restart it.")


def _say_start_failed(window) -> None:  # noqa: ANN001
    """Why the server never came up, in the loading window: its own words when it left some."""
    words = startup_status.get_failure() or "Tessellate did not start. Check the logs, then restart it."
    try:
        window.evaluate_js(f"window.__mmSetError && window.__mmSetError({json.dumps(words)})")
    except Exception as exc:
        logger.warning("server never came up, and couldn't show that in the window: %s", exc, exc_info=True)


def _folder_or_exit() -> None:
    """Stop with one sentence, before the lock is written, when the notebook's folder cannot be written."""
    from tessellate.core import start_check
    from tessellate.core.config import resolved_data_dir

    words = start_check.folder_trouble(resolved_data_dir())
    if words:
        _cannot_start(words)


def _cannot_start(words: str) -> None:
    """There is no window to say it in yet: the terminal, and on Windows a message box."""
    _close_bootloader_splash()
    print(words, file=sys.stderr)
    if sys.platform == "win32":
        message_box(words)
    raise SystemExit(1)


def _focus_window(window) -> None:
    """Best-effort: bring the window to the front and give it real input
    focus the moment it swaps from the loading page to the real app. Asked
    for directly, alongside the loading window itself, without this, the
    window that was sitting in front narrating startup progress is not
    guaranteed to still have focus once the swap happens, on every window
    manager/backend.

    Two independent attempts, neither load-bearing for the other: pywebview
    has no single `focus()` method with consistent behaviour across its
    GTK/Qt/WebView2/Cocoa backends: `show()` is the closest built-in, and
    only some of those backends treat it as focus-stealing rather than just
    un-hiding an already-visible window. So this also asks the *page itself*
    to focus its own OS window via plain DOM `window.focus()`, which every
    backend's underlying web engine already implements for exactly this, 
    and which works before the newly-loaded page has finished loading,
    since it acts on the window object rather than anything in the DOM.
    Wrapped the same way every other optional-pywebview-surface call in this
    file is: a missing method, or a platform that refuses a focus-steal
    request outright (some window managers do, by policy), is not worth
    crashing the launcher over.
    """
    _reassert_window_state(window)
    try:
        window.show()
    except Exception as exc:
        logger.debug("window.show() during focus handoff didn't work: %s", exc, exc_info=True)
    try:
        window.evaluate_js("window.focus()")
    except Exception as exc:
        logger.debug("couldn't ask the page to focus its own window: %s", exc, exc_info=True)


def _get_console_hwnd() -> int | None:
    """The Win32 handle of this process's own console window, or None.

    None means either this isn't Windows, or this Windows process genuinely
    has no console to show/hide, the packaged installer's PyInstaller build
    sets `console=False`, so `GetConsoleWindow()` correctly returns NULL
    there. Shared between the startup auto-hide below and the tray's own
    live toggle so both agree on the same handle.
    """
    try:
        import ctypes

        return ctypes.windll.kernel32.GetConsoleWindow() or None
    except Exception as exc:
        logger.warning("couldn't look up the console window: %s", exc, exc_info=True)
        return None


def _replace_process(argv: list[str]) -> None:
    """Start `argv` in place of this process: `os.execv` where that is what
    it says, a new process and an exit on Windows.

    **Windows has no exec.** CPython's `os.execv` there starts a new process
    and ends this one, and it hands the C runtime the arguments joined with
    spaces, **unquoted** (a documented, never-fixed CPython behaviour). The
    installed app lives in `...\\Programs\\MemoryMap AI\\Tessellate.exe`, so
    the restarted process read its own path as three arguments, argparse
    exited on "unrecognized arguments: AI\\Tessellate.exe", and the tray's
    Restart closed the app with nothing coming back (a source checkout under
    a folder with a space did the same). `subprocess.Popen` quotes each
    argument; this process then exits, as `execv` would have made it.
    """
    if sys.platform == "win32":
        import subprocess

        flags = 0
        if getattr(sys, "frozen", False):
            flags = 0x00000008 | 0x00000200  # DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP
            argv = [sys.executable, *argv[1:]]
        subprocess.Popen(argv, close_fds=True, cwd=os.getcwd(), creationflags=flags)  # noqa: S603
        _leave()
    os.execv(sys.executable, argv)


def _bring_forward(window) -> None:
    """Un-minimise, un-hide and focus the window: what a second launch, the tray,
    a reminder card and the desk companion ask for. `_focus_window` does the state
    handling, so every path that shows the window keeps it maximised."""
    _focus_window(window)


def _existing_instance():
    """`(state, lock)` for this data directory's `instance.lock`, with a copy
    that is still starting, or closing, waited for rather than raced: "live", "stale" or
    "none" (core/instance_lock.py)."""
    from tessellate.core import instance_lock
    from tessellate.core.config import resolved_data_dir

    state, lock = instance_lock.find_running(resolved_data_dir())
    if state == "starting":
        _splash_status("Tessellate is already starting...")
        state = "live" if instance_lock.wait_until_answering(lock.port) else "stale"
    elif state == "closing":
        _splash_status("Closing the last window...")
        instance_lock.wait_until_gone(lock)
        state = "stale"
    return state, lock


def _hand_off_to_running(lock, action: str) -> None:
    """A launch that found this notebook already open: bring its window
    forward, or open another window onto the same server. Never a second
    server on one data directory (the owner's decision: single instance by
    default, with "Open a new window on each launch" in Settings, About).

    A focus that fails (the running copy was started in browser mode and has
    no window, or it did not answer in time) falls through to a new window,
    because a second double-click that visibly does nothing reads as the app
    being broken.
    """
    from tessellate.core import instance_lock

    _close_launch_splash()
    _close_bootloader_splash()
    if action == "focus":
        if sys.platform == "win32":
            # Windows refuses a background process's own focus request;
            # this process, just launched by the person, may hand its right
            # to the foreground to the running one.
            try:
                import ctypes

                ctypes.windll.user32.AllowSetForegroundWindow(lock.pid)
            except Exception as exc:  # noqa: BLE001 - best effort
                logger.debug("AllowSetForegroundWindow failed: %s", exc)
        if instance_lock.request_focus(lock):
            print(f"Tessellate is already running (port {lock.port}); brought its window forward.")
            return
    _open_window_onto(lock)


def _open_window_onto(lock) -> None:  # noqa: ANN001
    """A window onto a server another process runs: no server thread, no
    tray, no loading page (the server is already up). Shares the running
    window's storage, since the saved sign-in and theme belong to the one
    address both windows open. Closing it ends this process only."""
    url = _entry_url(_window_url(lock.port), lock)
    try:
        import webview
    except ImportError:
        import webbrowser

        print("Tessellate is already running; opening it in your browser.")
        webbrowser.open(url)
        return
    from tessellate.core.config import resolved_data_dir

    from tessellate.core import opening, window_fit

    width, height = window_fit.WINDOW_SIZE
    window = webview.create_window(
        "Tessellate", url=url, width=width, height=height, min_size=window_fit.CREATE_MIN, text_select=True,
        shadow=window_fit.SHADOW,  # the frameless-only DWM margin (L-general-547)
        background_color=opening.window_ground(str(resolved_data_dir())),  # not a white frame first
    )
    window_fit.follow(window)
    storage = resolved_data_dir() / "webview"
    storage.mkdir(parents=True, exist_ok=True)
    try:
        webview.start(_focus_window, window, private_mode=False, storage_path=str(storage))
    except TypeError:
        webview.start(_focus_window, window)


def _desktop_preflight(hidden_relaunch: bool, background: bool = False) -> tuple | None:
    """Single instance, the hidden relaunch and the pywebview import: `(webview, show_on_startup)`, or None when
    this process has nothing more to do (it handed off, or fell back to the plain server)."""
    # Read the preference, and try a relaunch if it calls for one, before
    # anything else, including importing webview: if this is about to hand
    # off to a separate process and exit, nothing below matters. ConfigManager
    # reads preferences.json straight off disk with no server dependency at
    # all (deps.init_app_state hasn't run, and doesn't need to), so this is
    # safe before the server thread, or the process's own console, has
    # done anything.
    from tessellate.core import instance_lock
    from tessellate.core.config import ConfigManager

    # **Single instance first**, before the relaunch and before any window:
    # a launch that finds this notebook already open hands off to it and is
    # done, so it never pays for a relaunch, a loading page or a server.
    state, running = _existing_instance()
    action = instance_lock.decide(
        state, new_window=bool(ConfigManager().get_preference("new_window_on_launch", False))
    )
    if action != "start":
        _hand_off_to_running(running, action)
        return None
    if not background:
        _start_frozen_splash()

    show_on_startup = ConfigManager().get_preference("show_console_on_startup", True)
    relaunched = _maybe_relaunch_hidden(show_on_startup, hidden_relaunch)
    if relaunched is not None:
        raise SystemExit(RELAUNCHED_HIDDEN_EXIT_CODE)

    try:
        import webview  # the optional pywebview package
    except ImportError:
        print(
            "The desktop window needs the optional pywebview package:\n"
            "  pip install pywebview\n"
            "Starting the normal server instead, open http://localhost:8000"
        )
        _run_server_holding_lock()
        return None

    return webview, show_on_startup


def _desktop_console(show_on_startup: bool) -> tuple[int | None, bool, dict[int, str]]:
    """Hide the console unless asked to keep it: its handle, whether it is hidden now, and its window targets."""
    # Hide the console before starting anything else, unless the user has
    # asked to keep seeing it, asked for directly: "I want it to be hidden
    # but the user can make it show ... if they want", both as a startup
    # preference (Settings, this) and live (the tray toggle below). None on
    # any non-Windows platform, or the packaged installer's console-less
    # build: nothing to hide either way. Only reached at all when
    # _maybe_relaunch_hidden declined above: platform/frozen/preference
    # said not to, or spawning pythonw.exe itself failed, so this is now
    # the fallback path, not the primary one: same ShowWindow-based attempt
    # this app always had, kept for whatever situation made the relaunch
    # not apply.
    #
    # This used to run after _wait_for_server(), on the theory that reading
    # the preference needed deps.get_config()'s singleton, which create_app()
    # only builds on the server thread. That made the console fully visible
    # for the entire startup wait, which on a cold start (embeddings warmup,
    # etc.) is the same multi-second gap §"sometimes takes a while to
    # initially load" is about: so "hidden at startup" was true only after
    # a visible delay, reported directly as the console "still showing".
    # Reading the preference above, before the server thread starts, is what
    # fixed that half of it.
    console_hwnd = _get_console_hwnd() if sys.platform == "win32" else None
    console_hidden = False
    console_targets: dict[int, str] = {}
    if console_hwnd is not None:
        console_targets = _console_window_targets(console_hwnd)
        if not show_on_startup:
            _apply_console_visibility(console_targets, hidden=True)
            console_hidden = True
    return console_hwnd, console_hidden, console_targets


def _desktop_window(webview, hidden: bool = False):  # noqa: ANN001, ANN202
    """Open the loading window and wire the quit, fullscreen and splash handoffs; None when the web view cannot render."""
    # The window opens on the loading page immediately, before the server
    # thread has even started, let alone finished create_app()'s
    # migrations/embeddings-warmup/etc.: instead of waiting here for
    # _wait_for_server() the way this used to. Reported directly: someone
    # running with the console hidden (the `show_on_startup=False` branch
    # just above, or the packaged installer's console-less build) has no
    # terminal to watch either, so a window that doesn't open until the
    # server answers is, for them, no feedback at all that anything is
    # happening. The real server start, the phase narration, and the swap to
    # the real URL all happen in `_boot_and_swap`, run by `webview.start()`
    # below once this window is actually on screen (pywebview's own
    # `func=`/`args=`, the standard way to do post-open work without
    # blocking the window from appearing in the first place).
    # **Checked before the window that would fail to show anything useful**
    # (see `_webview2_runtime_missing`'s own docstring for why this exists
    # and what it is not verified against). A window pywebview cannot really
    # render is worse than no window: at least this says what is wrong.
    if _webview2_runtime_missing():
        _warn_webview2_missing()
        return None

    _claim_notebook()
    _splash_status("Opening the window...")
    from tessellate.core import opening, window_fit
    from tessellate.core.config import resolved_data_dir

    folder = str(resolved_data_dir())
    #: For the splash of the next launch: a look saved before the splash could follow it is caught here.
    opening.remember(folder, opening.saved(folder)[0])
    window = webview.create_window(
        "Tessellate",
        html=_loading_html(),
        width=window_fit.WINDOW_SIZE[0],
        height=window_fit.WINDOW_SIZE[1],
        # Small on purpose: WinForms scales it twice at high dpi, so the real
        # smallest size is set after the first show (window_fit, L861).
        min_size=window_fit.CREATE_MIN,
        # pywebview defaults this to False, which blocks selecting or copying text
        # ("can't highlight or copy text in the desktop view").
        text_select=True,
        shadow=window_fit.SHADOW,  # the frameless-only DWM margin (L-general-547)
        background_color=opening.window_ground(folder),  # not a white frame first
        **({"hidden": True} if hidden else {}),  # started with the computer: the tray icon opens it
    )
    _track_window_state(window)
    # Snap needs a smallest size that fits half the screen (L-general-433,
    # L861); the watcher logs every settled size and this app's window calls.
    window_fit.follow(window)
    # The in-app Quit (POST /shutdown) closes this window and ends the
    # process the way the tray's Quit does; SIGINT, the server-mode path,
    # never reaches a main thread inside the window's event loop.
    from tessellate.core import quit_hook

    quit_hook.set_quit_handler(lambda: _quit_from_app(window))
    # The documents focus mode's "Fill the whole screen": a web view's own
    # full screen fills the web view, not the window (INBOX 426 z), so the
    # page asks the window through `POST /desktop/fullscreen`.
    from tessellate.core import window_hook

    toggle_fullscreen = getattr(window, "toggle_fullscreen", None)
    if callable(toggle_fullscreen):
        toggle_fullscreen = window_fit.fullscreen_toggle(window)  # leaving keeps maximised
        window_hook.set_fullscreen_handler(toggle_fullscreen)
    # A PDF or a print with no print window of Windows' own: WebView2 does both by itself (the owner, 2026-12-22).
    if sys.platform == "win32":
        from tessellate.core import print_hook, webview_print

        print_hook.set_printer(webview_print.WebViewPrinter(window))
    # The handoff from start.bat's splash to this window. create_window has
    # returned, so this window is the one the user is about to be looking at;
    # the splash's job is over the moment it is.
    # Both splashes close when the loading window is really on screen (the
    # `shown` event), so there is one continuous splash with no bare gap
    # while the web view starts; without window events, now.
    try:
        window.events.shown += _close_bootloader_splash
        window.events.shown += _close_launch_splash
    except AttributeError:  # an older pywebview without window events
        _close_bootloader_splash()
        _close_launch_splash()
    return window


def _desktop_close_to_tray(window, tray_icon) -> None:  # noqa: ANN001
    """Closing the window hides it to the tray (with a first-time notice) instead of quitting."""
    if tray_icon is not None:
        # **Closing the window is not quitting the app, and it now says so.**
        # The hide itself has been here since the tray was added; what was
        # missing is everything around it. Reported as a thing to build, 
        # "maybe make it so the app window can be closed but the app will
        # still be open in the system tray, and then the window can be
        # reopened again. so there is a difference between minimising the app
        # and quitting the app", which is a fair description of what a
        # silent hide looks like from outside: the window vanishes, nothing
        # explains where it went, and the only way back is noticing an icon
        # you were never told to look for.
        #
        # Two things fix that and neither changes the hide:
        #
        # 1. **A preference.** `close_to_tray` defaults to on (a background
        #    notebook is the point of the tray) and can be turned off, in
        #    which case the X button quits properly, which is what someone
        #    who does not want a resident app expects it to do, and what the
        #    Linux/macOS builds already do for want of a tray.
        # 2. **One notice, the first time.** A balloon from the tray icon
        #    itself, so the explanation appears next to the thing being
        #    explained. Once per install, keyed on a preference: an app that
        #    tells you the same thing every time you close it is worse than
        #    one that never tells you.
        told_about_tray = {"done": False}

        def _on_closing() -> bool:
            return _close_to_tray(window, tray_icon, told_about_tray)

        window.events.closing += _on_closing


def _run_desktop(hidden_relaunch: bool = False, background: bool = False) -> None:
    """A real app window: uvicorn in a background thread,
    pywebview in front. Closing the window exits the process.

    `hidden_relaunch` is True only when this process IS the console-less
    `pythonw.exe` relaunch `_maybe_relaunch_hidden` spawned: see there for
    why relaunching, rather than hiding an already-created console, is
    "User view"'s actual mechanism now.
    """
    from tessellate.core import capture_window, instance_lock

    ready = _desktop_preflight(hidden_relaunch, background)
    if ready is None:
        return
    webview, show_on_startup = ready
    console_hwnd, console_hidden, console_targets = _desktop_console(show_on_startup)
    window = _desktop_window(webview, hidden=background)
    if window is None:
        return

    # `private_mode` defaults to True in pywebview, which throws away
    # localStorage and cookies when the window closes. The browser build keeps
    # a great deal in localStorage, the theme and every appearance key, the
    # "onboardingDone" flag, the auth token, the active tab, sidebar widths, 
    # so the desktop app was starting from scratch every single time. That is
    # one cause behind three separate reports (§35E): the theme resetting to
    # default, the onboarding tour showing on every launch, and having to sign
    # in again each time.
    #
    # The storage lives beside the notes rather than in pywebview's own
    # default, so "where your data is" stays one answer, and deleting the data
    # directory really does remove everything.

    _icon_path = _app_icon_path()
    _icon = str(_icon_path) if _icon_path.is_file() else None
    _set_windows_app_id()

    # Asked for directly, alongside the installer: a way to manage the app
    # without a terminal window sitting open, and a place for "close" to go
    # that isn't "quit", the whole point of a background app.  Optional in
    # the same way voice/semantic search are (see core/extras.py): a source
    # checkout without pystray+Pillow installed still gets a normal window,
    # it just closes for real instead of minimizing.
    #
    # Windows only, deliberately: see _start_tray's own docstring: this
    # runs pystray's event loop on a daemon thread while webview.start()
    # blocks the main one, which Windows' pystray backend tolerates and
    # macOS's does not (already excluded for exactly that reason). Linux's
    # GTK-based backend has the same main-thread-only UI constraint as
    # macOS's AppKit, so shipping the identical off-main-thread architecture
    # there risks the same class of crash on a platform this was never
    # built or run against, the Linux build gets a real window that closes
    # for real instead, the same fallback already in place when pystray
    # simply isn't installed.
    tray_icon = (
        _start_tray(window, _icon_path, console_hwnd, console_hidden, console_targets)
        if sys.platform == "win32"
        else None
    )
    _attach_desk_companion(webview, window, tray_icon)
    capture_window.attach(
        webview, window, lambda: f"http://{window_host(PORT)}:{PORT}",
        new_note=lambda: _tray_new_note(window), open_app=lambda: _bring_forward(window),
    )
    _desktop_close_to_tray(window, tray_icon)

    from tessellate.core.config import resolved_data_dir

    stop_notifier = _start_reminder_notifier(window, _icon_path, resolved_data_dir())
    storage = resolved_data_dir() / "webview"
    storage.mkdir(parents=True, exist_ok=True)
    try:
        from tessellate.core.window_teardown import run_window

        run_window(
            lambda: webview.start(  # blocks until the window closes; daemon dies with us
                _boot_and_swap,  # runs on its own thread once the window is open
                window,
                private_mode=False,
                storage_path=str(storage),
                **(({"icon": _icon}) if _icon else {}),
            ),
            # A restart's new copy that hit WebView2's benign teardown error
            # starts its window again (L-world-class-117).
            restarting="--restart-after" in sys.argv,
            relaunch=lambda: _spawn_detached(_relaunch_argv()),
        )
    except TypeError:
        # An older pywebview without one of the keyword arguments above
        # (icon/private_mode/storage_path): `func`/`args` have been part of
        # pywebview's `start()` since long before those, so this fallback
        # only drops the newer ones, never the loading-window handoff.
        # Starting with a forgetful window is much better than not starting
        # at all: the desktop app is the only way in for someone who
        # installed it that way.
        print(
            "This pywebview is too old to keep settings between launches "
            "(pip install -U pywebview). Starting anyway."
        )
        webview.start(_boot_and_swap, window)
    finally:
        # Only reached once the window is really gone (Quit, not a hide), 
        # an icon left running with no window behind it is a stray process
        # nothing can get back to. The background work was stopped by the
        # close itself where there is a tray; without one this is the only stop.
        _stop_background_work()
        if tray_icon is not None:
            tray_icon.stop()
        stop_notifier()
        instance_lock.set_focus_handler(None)
        instance_lock.release()


def _quit_from_app(window) -> None:  # noqa: ANN001
    _off_screen(window)
    _stop_background_work()
    try:
        window.destroy()
    except Exception:  # noqa: BLE001 - the exit below is the guarantee
        logger.debug("window.destroy failed during quit", exc_info=True)
    _leave()


def _off_screen(window) -> None:  # noqa: ANN001
    # The window goes first (the owner: "the quit application button is
    # a little slow"). Stopping the background work can wait up to 5s
    # for the autonomous scheduler to finish a write; that wait now
    # happens behind a window that is already gone, not in front of one
    # that looks frozen.
    # The companion is closed BEFORE the main window is hidden: hiding the main
    # window is what makes the companion due, and it then made its quick panel
    # (a new WebView2) in the middle of the quit, which was destroyed while
    # starting: "WebView2 initialization failed ... E_ABORT" (INBOX 1666).
    from tessellate.core import desk_companion

    desk_companion.shutdown()
    hide = getattr(window, "hide", None)
    if callable(hide):
        try:
            hide()
        except Exception:  # noqa: BLE001 - cosmetic; the exit below still runs
            logger.debug("window.hide failed during quit", exc_info=True)


def _close_to_tray(window, tray_icon, told_about_tray: dict) -> bool:  # noqa: ANN001
    try:
        from tessellate.core import deps

        config = deps.get_config()
        if not config.get_preference("close_to_tray", True):
            # A real quit, so the same teardown the tray's own Quit
            # does: this path skips the lifespan handler too.
            _off_screen(window)
            _stop_background_work()
            return True
        if not told_about_tray["done"] and not config.get_preference(
            "tray_hide_explained", False
        ):
            told_about_tray["done"] = True
            config.set_preference("tray_hide_explained", True)
            try:
                tray_icon.notify(
                    "Still running here. Click the icon to bring the "
                    "window back, or right-click it and choose Quit to close it "
                    "properly.",
                    "Tessellate",
                )
            except Exception as exc:  # noqa: BLE001  # balloons are optional
                logger.debug("couldn't show the tray balloon: %s", exc)
    except Exception as exc:  # noqa: BLE001  # never block a close
        logger.warning("close-to-tray check failed: %s", exc)
    window.hide()
    return False  # cancels the real close, pywebview just hides it


def _attach_desk_companion(webview, window, tray_icon):  # noqa: ANN001
    """The corner companion (`core/desk_companion.py`, BACKLOG 16): a second
    window shown while this one is in the tray and the preference is on.
    Only where there is a tray to put the window in. Returns None without one.

    `open_main` is what the companion's "Open Tessellate", a search hit and
    its Settings do: the window comes forward (which hides the companion) and,
    for the last two, a line of script the companion module has already
    checked. A locked app only comes forward: Settings carries the lock guard
    the tray's items carry, and a hit's address is only a route."""
    if tray_icon is None:
        logger.info("desk companion: not attached, there is no tray icon to put the window in")
        return None
    from tessellate.core import desk_companion

    def _open_main(script: str = "") -> None:
        # The same way a second launch brings the window forward: restored if it
        # was minimised (a bare `show` leaves it minimised on some backends; the
        # owner's Settings click did nothing visible, 2026-11-04), then shown and
        # focused. The script runs on a worker once it is up: `evaluate_js` on a
        # window that is not yet drawn can wait, and no click may wait on that.
        _bring_forward(window)
        if script:
            from tessellate.core import jobs

            def run() -> None:
                try:
                    window.evaluate_js(script)
                except Exception as exc:  # noqa: BLE001 - the window still came forward
                    logger.warning("the companion's script did not run in the app window: %s", exc)

            jobs.thread("desk-open-script", run)

    return desk_companion.attach(
        webview,
        window,
        _open_main,
        lambda: f"http://{window_host(PORT)}:{PORT}/desktop-companion.html",
        on_change=desk_companion.tray_marshal(tray_icon),
    )


def _start_reminder_notifier(window, icon_path: Path, data_dir: Path):  # noqa: ANN001
    """Due reminders as the system's own notifications, window shown or not
    (WORLD_CLASS_PLAN decision 69; `core/reminder_notifier.py`). A click on
    one brings the window forward on the Reminders tab, behind the same lock
    guard as the tray's items. Returns the stop, a no-op when this machine
    has no notifier."""

    def _open() -> None:
        window.show()
        _focus_window(window)
        try:
            window.evaluate_js(
                "if (document.getElementById('lock-overlay')?.classList.contains('hidden')"
                " && typeof switchTab === 'function') { switchTab('reminders'); }"
            )
        except Exception as exc:  # noqa: BLE001  # the window still came forward
            logger.warning("could not open the reminders from a notification: %s", exc)

    try:
        from tessellate.core import reminder_notifier

        from tessellate.core import desk_companion

        notifier = reminder_notifier.start(
            data_dir,
            on_open=_open,
            icon=str(icon_path) if icon_path.is_file() else None,
            # The desktop companion's overlay fetches a card for each reminder that falls due.
            on_due=desk_companion.carry_due,
        )
    except Exception as exc:  # noqa: BLE001  # notifications never stop the window
        logger.warning("reminder notifications are off: %s", exc)
        notifier = None
    return notifier.stop if notifier is not None else (lambda: None)


def _tray_image(Image, icon_path: Path):  # noqa: ANN001, ANN202
    """The tray icon bitmap: the .ico decoded now, or a flat brand square."""
    image = None
    if icon_path.is_file():
        try:
            # Pillow's ICO decoder warns "Image was not the expected size"
            # for any .ico whose largest frame doesn't match the size in its
            # directory header: true of frontend/icon.ico, and harmless here
            # since we only ever want the largest frame. Scoped to this one
            # call so a genuine UserWarning from elsewhere still surfaces.
            with warnings.catch_warnings():
                warnings.filterwarnings(
                    "ignore",
                    message="Image was not the expected size",
                    category=UserWarning,
                )
                image = Image.open(icon_path).convert("RGBA")  # decode now, not inside the tray thread
        except Exception as exc:  # noqa: BLE001  # Pillow raises ValueError/SyntaxError on a bad .ico too
            logger.warning("couldn't load %s for the tray icon: %s", icon_path, exc)
            image = None
    if image is None:
        # A flat brand-blue square rather than no icon at all, pystray
        # requires a real image, and a missing tray icon reads as "the app
        # crashed", not "cosmetic fallback".
        image = Image.new("RGBA", (64, 64), (74, 108, 247, 255))
    return image


def _tray_open(window) -> None:
    # `show()` un-minimises but does not raise or focus, so clicking Open
    # while the window was merely *behind* something did nothing visible, 
    # which reads as the menu item being broken. `_focus_window` is the
    # same helper the loading-window handoff already uses for this.
    window.show()
    _focus_window(window)

def _tray_toggle_console(window, icon, console_hwnd, console_targets, console_state) -> None:
    if console_hwnd is None:
        return
    going_hidden = not console_state["hidden"]

    # Best-effort, same as the startup path's own fallback: works for
    # legacy conhost, a no-op under Windows Terminal's ConPTY (see
    # _maybe_relaunch_hidden's docstring): which the restart below is
    # what actually guarantees, at the cost of a brief relaunch instead
    # of an instant toggle.
    _apply_console_visibility(console_targets or {console_hwnd: _window_class_name(console_hwnd)}, hidden=going_hidden)
    console_state["hidden"] = going_hidden

    try:
        from tessellate.core import deps

        deps.get_config().set_preference("show_console_on_startup", not going_hidden)
    except Exception as exc:
        # Remembering the choice is a nicety on top of the live toggle,
        # which has already happened above, never let a failure here
        # make the menu item look like it did nothing.
        logger.warning("couldn't save the console visibility preference: %s", exc, exc_info=True)

    # The reliable half: relaunch into the correct mode from scratch
    # rather than trust the ShowWindow attempt just above actually
    # worked: same _spawn_desktop the startup path and the
    # Settings-triggered restart both use, so all three take identical
    # action for the same mode switch.
    process = _spawn_desktop(hidden=going_hidden, restart_after=os.getpid())
    if process is None:
        return  # nothing to relaunch into; the ShowWindow attempt above is all there is

    _stop_background_work()
    icon.stop()
    window.destroy()
    _leave()

def _tray_go(window, js: str):
    """A tray item that brings the window forward and *lands somewhere*.

    Reported directly: "the options and buttons in the system tray dont
    fully navigate to the propper features, just the tabs or settings
    modal." Two items existed and each hand-rolled the same three steps, 
    show, focus, evaluate a string of JS, so adding a third meant copying
    them again, which is why there was never a third.

    Every generated item carries the same lock guard, and that is the
    reason this is a factory rather than a list of one-liners: a tray menu
    must never reach past the lock screen, and a guard that has to be
    remembered per item is a guard that will be forgotten. Locked, the
    window still comes forward, the person asked for the app, and the
    honest answer is the lock screen, not nothing happening.

    **Also closes Settings first, if it's open.** Reported directly, on
    "Reminders" specifically but asked to apply to "the others" too: a
    tray item that calls `switchTab(...)` switches the tab *underneath*
    an open Settings modal, which is a full-screen overlay, the tab
    changes, nothing about it is visible, and clicking Reminders reads as
    broken. `switchTab()` itself has no opinion on a modal sitting on top
    of it; closing that modal first is this factory's job, applied once
    here rather than repeated (or, as happened once already, forgotten)
    per item.
    """
    close_settings_first = (
        "if (typeof settingsModalOpen === 'function' && settingsModalOpen()"
        " && typeof closeSettingsModal === 'function') { closeSettingsModal(); }"
    )

    def run(icon, item) -> None:
        window.show()
        _focus_window(window)
        try:
            window.evaluate_js(
                "if (document.getElementById('lock-overlay')"
                "?.classList.contains('hidden')) {"
                + close_settings_first
                + js
                + "}"
            )
        except Exception as exc:  # noqa: BLE001  # a menu item is not worth a crash
            logger.warning("tray navigation failed: %s", exc)

    return run

def _tray_view_logs(window) -> None:
    # Reported directly, twice: this used to open Settings unconditionally
    # (reaching straight past the lock screen, fixed once already, see
    # the lock-overlay guard below) and, separately, never actually landed
    # on the Logs section, it called `openSettingsModal()` with no
    # argument and then `showSettingsSection('logs')`, a function that
    # does not exist anywhere in the frontend (grepped, not assumed) and
    # so silently did nothing past opening Settings on whatever section it
    # last had open. `openSettingsModal(section)` already takes the
    # section directly: every other settings-bound tray item below
    # already calls it this way (`openSettingsModal('tasks')`,
    # `openSettingsModal('models')`); this was the one holdout.
    window.show()
    _focus_window(window)
    window.evaluate_js(
        "if (document.getElementById('lock-overlay')?.classList.contains('hidden')"
        " && typeof openSettingsModal === 'function') {"
        " openSettingsModal('logs'); }"
    )

def _tray_restart(window, icon) -> None:
    # Re-execs this same process rather than spawning a second one, no
    # window during the gap, and never two copies of the app arguing
    # over the same SQLite file if something goes wrong mid-relaunch.
    #
    # The argv has to be built differently for the two install types, and
    # getting it wrong broke Restart in exactly the build where it is
    # hardest to notice. `[sys.executable, *sys.argv]` is right from
    # source, where `sys.executable` is python.exe and `sys.argv[0]` is the
    # script: but in a PyInstaller build **both are the .exe**, so that
    # form passes the executable's own path as a positional argument.
    # `parse_args` has no positionals, so it exits(2) on "unrecognized
    # arguments", and the packaged app has no console to print that to:
    # the user clicks Restart, the window closes, and nothing comes back.
    argv = list(sys.argv) if getattr(sys, "frozen", False) else [sys.executable, *sys.argv]
    # A Restart is not a repair: launched from the Start Menu's "Repair
    # Tessellate", the argv carries --reinstall, and restarting with it
    # cleared the window's saved sign-in and theme a second time.
    argv = [argv[0], *(arg for arg in argv[1:] if arg != "--reinstall")]
    argv = [*argv, "--restart-after", str(os.getpid())]
    _stop_background_work()
    icon.stop()
    window.destroy()
    _replace_process(argv)

def _tray_quit(window, icon) -> None:
    # **Before the hard exit below, not after it, there is no after.**
    # Reported directly: "make sure that if the app is quit, all ai tasks
    # and bg tasks stop as well." `os._exit(0)` skips every shutdown hook
    # this process has, including the lifespan handler that calls exactly
    # this function, so quitting from the tray was the one exit path that
    # left a pip install and a SearXNG server running with nothing left to
    # own them.
    _stop_background_work()
    icon.stop()
    window.destroy()
    # window.destroy() runs on this thread (pystray's own), not the main
    # thread blocked inside webview.start(), reported directly: Quit
    # closed the window but left the process (and the uvicorn server
    # thread behind it) running, because a cross-thread destroy call
    # isn't guaranteed to actually unblock that main-thread wait. A hard
    # exit is the same shape _restart already trusts (os.execv, no
    # graceful winddown either) and guarantees the process, and the
    # terminal it's running in: actually ends.
    _leave()

def _tray_new_note(window) -> None:
    """Straight to an empty note, focused and ready to type.

    The reason a tray icon earns its place in a notebook app: the whole
    point of "capture it before you lose it" is not having to find the
    window, pick a tab and click into a box first. Everything else on this
    menu is app management; this is the only item that does the app's
    actual job. The system-wide shortcut runs it too.

    In the quick capture window (core/capture_window.py), over whatever is
    open; with none to show, in the app's own, guarded by the lock overlay as
    View logs is and by `typeof`, for a click while the page is loading.
    """
    from tessellate.core import capture_window

    if capture_window.show():
        return
    window.show()
    _focus_window(window)
    window.evaluate_js(
        "if (!document.getElementById('lock-overlay')?.classList.contains('hidden')) {}"
        " else if (typeof switchTab === 'function') {"
        " if (typeof settingsModalOpen === 'function' && settingsModalOpen()"
        " && typeof closeSettingsModal === 'function') { closeSettingsModal(); }"
        " switchTab('notes');"
        " document.getElementById('entry-content')?.focus(); }"
    )


def _tray_menu_items(pystray, window, console_hwnd, console_hidden, console_targets=None) -> list:  # noqa: ANN001
    """The tray's menu, in order, built from `pystray` (a parameter so a test
    can pass a stand-in; the real module only imports on Windows desktops).
    A separate step from `_start_tray` (L965) so the menu is testable without
    a tray, a thread or a window."""
    from tessellate.core import desk_companion

    console_state = {"hidden": console_hidden}

    def _console_hidden(item) -> bool:  # noqa: ANN001
        return console_state["hidden"]

    # Everything a tray icon is for: capture something, ask something, check
    # on the app, get to the settings that matter. Each item lands on the
    # feature rather than on the tab that contains it, see `_tray_go`.
    menu_items = [
        pystray.MenuItem("Open Tessellate", lambda icon, item: _tray_open(window), default=True),
        pystray.MenuItem("New note", lambda icon, item: _tray_new_note(window)),
        pystray.MenuItem(
            "Ask a question",
            _tray_go(window, "if (typeof switchTab === 'function') { switchTab('chat');"
                " document.getElementById('chat-input')?.focus(); }"),
        ),
        pystray.MenuItem(
            "Search everything",
            _tray_go(window, "if (typeof openPalette === 'function') openPalette();"
                " else if (typeof switchTab === 'function') switchTab('library');"),
        ),
        pystray.MenuItem(
            "Record a meeting",
            _tray_go(window, "if (typeof openMeetingRecorder === 'function') openMeetingRecorder();"),
        ),
        pystray.MenuItem(
            "Reminders",
            _tray_go(window, "if (typeof switchTab === 'function') switchTab('reminders');"),
        ),
        pystray.MenuItem(
            "Whiteboard",
            _tray_go(window, "if (typeof switchTab === 'function') switchTab('whiteboard');"),
        ),
        pystray.MenuItem(
            "Background tasks",
            _tray_go(window, "if (typeof openSettingsModal === 'function') openSettingsModal('tasks');"),
        ),
        pystray.MenuItem(
            "Settings",
            _tray_go(window, "if (typeof openSettingsModal === 'function') openSettingsModal();"),
        ),
        pystray.MenuItem("View logs", lambda icon, item: _tray_view_logs(window)),
        pystray.Menu.SEPARATOR,
        # The other half of "there is a difference between minimising the app
        # and quitting the app", the same hide the window's own close button
        # now does, reachable from here so the behaviour is discoverable
        # rather than only ever happening to you.
        pystray.MenuItem("Hide to tray", lambda icon, item: window.hide()),
        # The corner companion (core/desk_companion.py): the same switch as
        # Settings, so a person who finds the tray first can turn it on there.
        desk_companion.tray_menu_item(pystray),
        desk_companion.tray_snooze_item(pystray),
    ]
    if console_hwnd is not None:
        menu_items.append(
            pystray.MenuItem(
                "Hide console window",
                lambda icon, item: _tray_toggle_console(
                    window, icon, console_hwnd, console_targets, console_state
                ),
                checked=_console_hidden,
            )
        )
    menu_items += [
        pystray.MenuItem("Restart", lambda icon, item: _tray_restart(window, icon)),
        pystray.MenuItem("Quit", lambda icon, item: _tray_quit(window, icon)),
    ]
    return menu_items


def _start_tray(
    window,
    icon_path: Path,
    console_hwnd: int | None,
    console_hidden: bool,
    console_targets: dict[int, str] | None = None,
):
    """The system tray icon: Open / View logs / Restart / Quit.

    Returns None: and the caller falls back to an ordinary window that
    really closes on the X button, when pystray or Pillow aren't installed.
    Both are optional for the same reason pywebview itself is (core/extras.py):
    a source checkout that never asked for the desktop window shouldn't need
    them, and the packaged Windows installer bundles both so this path is
    always taken there.

    Runs pystray's own event loop in a daemon thread: `webview.start()` below
    blocks the main thread until the window is really destroyed, and pystray's
    `run()` blocks too: two things that both want to block forever can't
    share one thread. Windows' pystray backend (the only platform this ships
    on) tolerates running off the main thread; that would not be true on
    macOS, which is one reason the desktop build doesn't target it.
    """
    try:
        import pystray
        from PIL import Image
    except ImportError:
        logger.info(
            "no system tray: install pystray + Pillow for one "
            "(pip install pystray Pillow), or use the Windows installer, "
            "which bundles both"
        )
        return None
    except Exception as exc:
        # Not just ImportError: pystray picks a backend at import time (Xorg,
        # AppKit, win32...) and that backend's own init can raise anything, 
        # found in this sandbox as Xlib.error.DisplayNameError on a headless
        # Linux box with no X server. A missing tray icon is cosmetic; the
        # window is not, so this must degrade the same way a genuinely
        # missing package does rather than take the whole launcher down.
        logger.warning("system tray unavailable, continuing without one: %s", exc, exc_info=True)
        return None

    image = _tray_image(Image, icon_path)

    # Running from start.bat/start-desktop.bat rather than the packaged
    # installer (whose PyInstaller build sets console=False, so there is no
    # window to find) leaves a cmd.exe console sitting behind the app. The
    # "Hide console window" item is the *live* control for it; `console_hwnd`
    # and its initial `console_hidden` state come from the caller, which
    # already applied the show_console_on_startup preference before the
    # window opened.
    menu_items = _tray_menu_items(pystray, window, console_hwnd, console_hidden, console_targets)
    icon = pystray.Icon(
        "memorymap",
        image,
        "Tessellate",
        pystray.Menu(*menu_items),
    )
    from tessellate.core import desk_companion, jobs

    desk_companion.set_tray_refresh(desk_companion.tray_marshal(icon))
    jobs.thread("tray-icon", lambda: _run_tray_loop(icon))
    return icon


def _run_tray_loop(icon) -> None:  # noqa: ANN001
    # A daemon thread swallows its own exceptions, so a tray that failed
    # to appear (bad backend, icon error) left no trace in the log and
    # the window then hid on close with nothing to bring it back.
    def _ready(icon_) -> None:
        icon_.visible = True
        logger.info("system tray icon shown")

    try:
        icon.run(setup=_ready)
    except Exception:  # noqa: BLE001
        logger.exception("system tray icon failed to start")


def _capture() -> int:
    """`memorymap --capture`: open the one-line capture window onto the copy
    of Tessellate already running on this notebook (WORLD_CLASS_PLAN H9, quick
    capture from anywhere). Bound to a key in the system's own keyboard
    settings, it is a global capture hotkey with no hook of this app's in the
    operating system and no new dependency: the window is a page in the
    person's own browser, signed in with the app's own token.
    """
    import webbrowser

    state, running = _existing_instance()
    if state != "live":
        print("Tessellate is not running on this notebook. Start it, then capture again.")
        return 1
    page = f"http://{window_host(running.port)}:{running.port}/capture.html"
    webbrowser.open(_entry_url(page, running, capture=True), new=1)
    return 0


#: How long `--open-tab` waits for the server beside it: a first start after an update can run long migrations.
TAB_WAIT_SECONDS = 600.0


def _open_tab(url: str) -> int:
    """`--open-tab URL`, run by start.bat and start.sh: the person's own browser at `url` as soon as the app answers
    there, with what shows the page is on this computer when the copy there is this notebook's."""
    import webbrowser
    from urllib.parse import urlsplit

    from tessellate.core import instance_lock
    from tessellate.core.config import resolved_data_dir

    port = urlsplit(url).port or PORT
    if not instance_lock.wait_until_answering(port, TAB_WAIT_SECONDS):
        return 1
    lock = instance_lock.read_lock(instance_lock.lock_path(resolved_data_dir()))
    webbrowser.open(_entry_url(url, lock) if lock is not None and lock.port == port else url)
    return 0


def _run_subcommand() -> None:
    """`tool` and the two helpers, which run and exit here; anything else returns."""
    #: `tessellate tool NAME --json ARGS` (L-general-8): a subcommand ahead of
    #: the flags, so it is read before argparse sees an unknown positional.
    if sys.argv[1:2] == ["tool"]:
        _close_bootloader_splash()
        from tessellate import mcp_server

        #: Descriptor 1, as `_run_mcp` does: a windowed build has pointed
        #: `sys.stdout` at a log file, and the caller reads the pipe.
        with open(1, "w", encoding="utf-8", newline="\n", closefd=False) as out:  # noqa: SIM115
            raise SystemExit(mcp_server.run_tool_command(sys.argv[2:], stdout=out))
    #: The children of a packaged build, which has no `python -m` (`ai/llama_process.py`, `ai/captions_process.py`).
    if sys.argv[1:2] in (["llama-helper"], ["captions-helper"]):
        _close_bootloader_splash()
        from tessellate.ai import captions_helper, llama_helper
        from tessellate.core import extras

        extras.activate_frozen_extras()
        helper = llama_helper if sys.argv[1] == "llama-helper" else captions_helper
        raise SystemExit(helper.main(sys.argv[2:]))


def main() -> None:
    _ensure_std_streams()
    _run_subcommand()
    parser = argparse.ArgumentParser(prog="tessellate", description="Tessellate")
    parser.add_argument(
        "--desktop",
        action="store_true",
        help="open Tessellate in its own app window (needs pywebview)",
    )
    parser.add_argument(
        "--export",
        metavar="PATH",
        help="write your notes to PATH as a Markdown zip (as Settings downloads) and exit",
    )
    parser.add_argument("--leave-private", action="store_true", help="with --export: leave private notes out")
    parser.add_argument(
        "--mcp",
        action="store_true",
        help="serve this notebook's tools, notes and skills to an MCP client over "
        "standard input and output; Settings, Tools it can use shows the config",
    )
    parser.add_argument("--print-config", action="store_true", help="with --mcp: print the client config JSON, then exit")
    parser.add_argument(
        "--reset-password",
        action="store_true",
        help="forgot your password: clear it so you can set a new one "
        "(private notes encrypted with it are lost)",
    )
    parser.add_argument(
        "--reinstall",
        action="store_true",
        help="one-click repair: clear the cached window profile, then start "
        "normally (what the installer's \"Repair Tessellate\" shortcut runs; "
        "notes and preferences are never touched)",
    )
    parser.add_argument(
        "--capture",
        action="store_true",
        help="open a one-line capture window on the running Tessellate and exit "
        "(bind it to a key in your system's keyboard settings)",
    )
    # Internal: the start files' own browser tab (`_open_tab`).
    parser.add_argument("--open-tab", metavar="URL", help=argparse.SUPPRESS)
    # Internal: set by _maybe_relaunch_hidden's own pythonw.exe relaunch to
    # mark "this already is the console-less process," so it doesn't try to
    # relaunch itself again. Not something a person should ever type, hence
    # SUPPRESS rather than a documented flag.
    parser.add_argument("--hidden-relaunch", action="store_true", help=argparse.SUPPRESS)
    # Internal: what the computer's start-up list runs (core/start_with.py).
    parser.add_argument("--in-background", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--data-dir", metavar="PATH", help=argparse.SUPPRESS)
    # Internal: the Windows installer's optional-packages page (installer.iss)
    # runs this after copying the app, with the ids the person ticked.
    parser.add_argument("--install-extras", metavar="IDS", help=argparse.SUPPRESS)
    # Internal: a restart's new copy, told the pid it replaces (`restart_app`).
    parser.add_argument("--restart-after", type=int, metavar="PID", help=argparse.SUPPRESS)
    args = parser.parse_args()
    launcher_background.use_notebook(args.data_dir)
    if args.restart_after:
        _wait_for_exit(args.restart_after)
    #: Settings' Restart can only restart a copy this launcher started (not a
    #: bare `uvicorn --factory`, not the tests): this says it was.
    os.environ["TESSELLATE_LAUNCHED"] = "1"
    _splash_status("Loading Tessellate...")
    from tessellate.core import extras

    extras.activate_frozen_extras()
    _one_job(args)
    if args.reinstall:
        _repair_unless_open()
    if args.in_background:
        _run_in_background()
    elif args.desktop:
        _run_desktop(hidden_relaunch=args.hidden_relaunch)
        _leave()
    else:
        _close_bootloader_splash()
        state, running = _existing_instance()
        if state == "live":
            # One server per data directory in browser mode as well: the
            # launcher scripts already open a browser onto a copy on their
            # own port, and this covers a copy on another port.
            print(f"Tessellate is already running on this notebook: http://{window_host(running.port)}:{running.port}")
            return
        _run_server_holding_lock()


def _one_job(args: argparse.Namespace) -> None:
    """The flags that do one thing and end, with its exit code: no server and no window. Returns when none was given."""
    from tessellate.core import extras

    jobs_by_flag = (
        (args.install_extras, lambda: int(bool(extras.install_blocking([p.strip() for p in args.install_extras.split(",") if p.strip()])))),
        (args.open_tab, lambda: _open_tab(args.open_tab)),
        (args.capture, _capture),
        (args.mcp, lambda: _run_mcp(print_config=args.print_config)),
        (args.export, lambda: _export_markdown(args.export, args.leave_private)),
        (args.reset_password, _reset_password),
    )
    for given, run in jobs_by_flag:
        if given:
            # Only the desktop window takes the bootloader splash down when it shows; every other mode of a
            # packaged build closes it, or it would stay on screen for as long as the process runs.
            _close_bootloader_splash()
            raise SystemExit(run())


def _repair_unless_open() -> None:
    """`--reinstall`: clear the cached window profile, unless a running copy holds it."""
    # **Not under a running copy.** The profile is the open window's live WebView2 folder: on Windows its
    # files are locked, so `rmtree(ignore_errors=True)` deleted the unlocked half and left a profile neither
    # old nor fresh, and the launch only brought the running window forward. Quit, then Repair, works.
    state, _running = _existing_instance()
    if state in ("live", "starting"):
        print(
            "Tessellate is open, so its window cache is in use and was not cleared. Quit it from the tray icon, then run Repair again."
        )
    else:
        _repair_install()


def _run_in_background() -> None:
    """Started with the computer: no window comes forward, and one already running is left alone."""
    from tessellate.core import instance_lock, start_with

    _close_bootloader_splash()
    if _existing_instance()[0] == "live":
        return
    if start_with.has_tray():
        _run_desktop(hidden_relaunch=True, background=True)
        _leave()
    _claim_notebook()
    try:
        launcher_background.serve_and_announce(_run_server, lambda: _entry_url(_window_url(PORT)), _app_icon_path())
    finally:
        instance_lock.release()


def _run_server_holding_lock() -> None:
    """`_run_server`, with this data directory's `instance.lock` held for as
    long as it runs, so a desktop launch finds it and opens a window onto it
    rather than starting a second server."""
    from tessellate.core import instance_lock, running_copies, start_check
    from tessellate.core.config import resolved_data_dir

    _folder_or_exit()
    instance_lock.claim(resolved_data_dir(), PORT)
    running_copies.prune_in_background()
    try:
        _run_server()
    except start_check.CannotOpenError as refused:
        _cannot_start(str(refused))
    except ImportError as exc:
        _cannot_start(_app_broken(exc))
    finally:
        instance_lock.release()


if __name__ == "__main__":
    # First, before any window or server: in a packaged build the reader's
    # child process (core/parse_guard.py) is this same exe started again, and
    # this is what makes that start run the child instead of a second app.
    import multiprocessing

    multiprocessing.freeze_support()
    from tessellate import launcher_relaunch

    launcher_relaunch.EXIT_DEADLINE = 10.0
    main()
