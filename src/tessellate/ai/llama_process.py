"""Run the built-in model runner as a local child process (L-chat-873).

The two Packages rows (`localllm`, the llama-cpp-python engine, and
`localmodel`, the pinned GGUF) put the pieces on disk; this module starts
`ai/llama_helper.py` from them and nobody else does. It is the captions
helper's shape (`ai/captions_process.py`): a log file, `NO_WINDOW`, the port
read from the child's first stdout line, a bounded restart, terminate on stop.

**Lazy.** Nothing starts at boot. The provider (`BuiltinLlamaClient`) calls
`ensure_started()` before its first request; the child loads the model (a
second or two for the pinned 0.5B file) and answers `GET /`.

**Port and secret, per start.** The child binds a port the system picks and
prints it, so the address is never one another program could have taken
first; `key()` is the secret each request must carry.

**Stop.** `IDLE_STOP_SECONDS` after the last request, at app shutdown
(`atexit`), on Remove or reinstall of either row, and when its stdin closes.
"""

from __future__ import annotations

import atexit
import logging
import os
import queue
import secrets
import subprocess  # noqa: S404  # fixed args, no shell
import sys
import threading
import time
from pathlib import Path

import requests

from tessellate.core import egress, extras, extras_model, hardware, jobs
from tessellate.core.extras_bundles import LOCALLLM_IDS
from tessellate.core.subproc import NO_WINDOW, last_words

from . import llama_helper

logger = logging.getLogger("tessellate.llama")

START_TIMEOUT = 60.0
POLL_SECONDS = 0.2
IDLE_STOP_SECONDS = 900.0
RESTART_WINDOW = 600.0
MAX_RESTARTS = 3
CONTEXT = 4096
#: Free memory below which the child is not started (measured: see CHANGELOG, built-in model).
MIN_FREE_GB = 0.8

ENGINE_ID = "localllm"
MODEL_ID = "localmodel"

NOT_INSTALLED_HINT = "Install the built-in model in Settings, Packages."
STOPPED_HINT = "The built-in model keeps stopping. Free some memory, or reinstall it in Settings, Packages."
NOT_STARTED_HINT = "The built-in model didn't start. Free some memory, or reinstall it in Settings, Packages."
CRASHED_HINT = "The built-in model stopped mid-answer. Ask again."
LOW_MEMORY_HINT = "Not enough free memory for the built-in model. Close other programs, then ask again."

clock = time.monotonic
sleep = time.sleep


class HelperError(RuntimeError):
    """The runner could not be started; the message is a sentence for the person."""


_lock = threading.RLock()
_proc: subprocess.Popen | None = None
_port = 0
_key = ""
_crashes: list[float] = []
_last_use: float | None = None
_timer: threading.Timer | None = None


def model_path() -> Path | None:
    folder = extras.download_ready(MODEL_ID)
    return folder / extras_model.LOCAL_MODEL_FILE if folder else None


def installed() -> bool:
    """Both rows are there: the engine importable, the model on disk."""
    return extras.is_installed(extras.EXTRAS_BY_ID[ENGINE_ID]) and model_path() is not None


def unready_hint() -> str:
    """What the Models screen says while the built-in model cannot answer."""
    return STOPPED_HINT if gave_up() else NOT_INSTALLED_HINT


def model_name() -> str:
    """The name the runner lists its model under: the file's stem."""
    return Path(extras_model.LOCAL_MODEL_FILE).stem


def base_url() -> str:
    """The running child's `/v1` address; port 0 while there is none."""
    return f"http://127.0.0.1:{_port}/v1"


def key() -> str:
    return _key


def _alive() -> bool:
    return _proc is not None and _proc.poll() is None


def running() -> bool:
    return _alive() and bool(_port)


def crashed(wait: float = 1.0) -> bool:
    """Did the child die under an answer? Waits briefly: the socket closes before the process is reaped."""
    proc = _proc
    if proc is None:
        return False  # stopped on purpose
    try:
        proc.wait(timeout=wait)
    except subprocess.TimeoutExpired:
        return False
    return True


def gave_up() -> bool:
    now = clock()
    return sum(1 for t in list(_crashes) if now - t < RESTART_WINDOW) > MAX_RESTARTS


def _note_crash() -> None:
    now = clock()
    _crashes[:] = [t for t in _crashes if now - t < RESTART_WINDOW] + [now]


def _command(model: Path) -> list[str]:
    #: A packaged build has no Python of its own to call: the app runs itself
    #: (`__main__`'s `llama-helper`), on the interpreter the engine was installed for.
    start = [sys.executable, "llama-helper"] if getattr(sys, "frozen", False) else [sys.executable, "-m", "tessellate.ai.llama_helper"]
    threads = max(1, (os.cpu_count() or 2) - 1)
    return [*start, "--model", str(model), "--threads", str(threads), "--context", str(CONTEXT), "--exit-on-stdin-close"]


def _env(secret: str) -> dict[str, str]:
    return {**os.environ, llama_helper.KEY_ENV: secret}


def _log_path() -> Path:
    from tessellate.core.config import ConfigManager

    return ConfigManager().data_dir / "logs" / "llama-helper.log"


def _read_port(proc: subprocess.Popen, deadline: float) -> int:
    lines: queue.Queue[str] = queue.Queue()

    def pump() -> None:
        try:
            for line in proc.stdout:  # type: ignore[union-attr]
                lines.put(line)
        except (OSError, ValueError):
            pass  # the pipe closed under us; the reader times out
        lines.put("")

    jobs.thread("llama-helper-stdout", pump)
    try:
        first = lines.get(timeout=max(0.1, deadline - clock()))
    except queue.Empty:
        return 0
    try:
        found = int(first.strip())
    except ValueError:
        return 0
    return found if 0 < found < 65536 else 0


@egress.labelled("Waiting for the built-in model on this computer to start")
def _healthy(found: int) -> bool:
    session = requests.Session()
    session.trust_env = False  # never through a proxy: this is loopback
    try:
        return session.get(f"http://127.0.0.1:{found}/", headers={"Authorization": f"Bearer {_key}"}, timeout=1).status_code == 200
    except requests.RequestException:
        return False


def _spawn(model: Path) -> None:
    global _proc, _port, _key
    log = _log_path()
    log.parent.mkdir(parents=True, exist_ok=True)
    handle = log.open("w", encoding="utf-8")
    _key = secrets.token_urlsafe(32)
    try:
        proc = subprocess.Popen(  # noqa: S603  # fixed args, no shell
            _command(model), stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=handle,
            env=_env(_key), start_new_session=True, creationflags=NO_WINDOW, text=True,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        logger.warning("Couldn't start the built-in model: %s", type(exc).__name__)
        raise HelperError(NOT_STARTED_HINT) from exc
    finally:
        handle.close()
    _proc, _port = proc, 0
    deadline = clock() + START_TIMEOUT
    found = _read_port(proc, deadline)
    while found and clock() < deadline and proc.poll() is None:
        if _healthy(found):
            _port = found
            return
        sleep(POLL_SECONDS)
    logger.warning("The built-in model did not start: %s", last_words(proc, log))
    _kill()
    raise HelperError(NOT_STARTED_HINT)


def _kill() -> None:
    global _proc, _port
    proc, _proc, _port = _proc, None, 0
    if proc is None:
        return
    try:
        if proc.stdin:
            proc.stdin.close()  # the helper exits when its stdin closes
    except OSError:
        pass  # already closed by a dead child
    if proc.poll() is None:
        proc.terminate()
        try:
            proc.wait(timeout=3)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(timeout=3)
    #: Only once the child is gone: the stdout reader thread holds the pipe's
    #: lock while it waits for a line, so closing it earlier blocks here.
    try:
        if proc.stdout:
            proc.stdout.close()
    except OSError:
        pass  # already closed by a dead child


def ensure_started() -> str:
    """The runner's `/v1` address, starting it if it is not running. Raises `HelperError` with a sentence."""
    with _lock:
        if running():
            _touch()
            return base_url()
        if gave_up():
            raise HelperError(STOPPED_HINT)
        model = model_path()
        if model is None or not installed():
            raise HelperError(NOT_INSTALLED_HINT)
        if _proc is not None:  # it was running and is not now: a crash
            _note_crash()
            _kill()
            if gave_up():
                raise HelperError(STOPPED_HINT)
        free = hardware.free_memory_gb()
        if free is not None and free < MIN_FREE_GB:
            raise HelperError(LOW_MEMORY_HINT)
        try:
            _spawn(model)
        except HelperError:
            _note_crash()
            raise
        atexit.unregister(stop)
        atexit.register(stop)
        _touch()
        return base_url()


def _touch() -> None:
    """A request is about to go out: restart the idle wait."""
    global _last_use, _timer
    _last_use = clock()
    if _timer is not None:
        _timer.cancel()
    _timer = jobs.timer(IDLE_STOP_SECONDS, idle_check)


def idle_check() -> bool:
    """Stop the runner when nothing has asked it for the idle wait; True if it stopped."""
    with _lock:
        if _last_use is None or clock() - _last_use < IDLE_STOP_SECONDS:
            return False
        stop()
        return True


def stop() -> None:
    """Stop the runner now (Remove, shutdown, atexit, idle). Safe to repeat."""
    global _last_use, _timer
    with _lock:
        if _timer is not None:
            _timer.cancel()
            _timer = None
        _last_use = None
        _crashes.clear()
        _kill()


def reset_for_tests() -> None:
    stop()


#: A reinstall or removal of the engine or the model replaces a file the runner holds open.
extras.on_release(LOCALLLM_IDS, stop)
