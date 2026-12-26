"""A start with no window (`--in-background`, L-general-4744): what the computer's own start-up list runs.

On Windows it is the desktop app with its window hidden and its tray icon showing. Elsewhere there is no tray to come
back from, so only the app itself runs; opening Tessellate later finds it and opens a window on it (`_hand_off_to_running`).
Reminders are announced either way. Imports nothing from `__main__`, as launcher_relaunch.py says.
"""

from __future__ import annotations

import logging
import os
import webbrowser
from pathlib import Path
from typing import Callable

logger = logging.getLogger("tessellate.launcher")


def use_notebook(folder: str | None) -> None:
    """`--data-dir`: the notebook this start is for, set before anything reads it."""
    if folder:
        os.environ["TESSELLATE_DATA_DIR"] = str(Path(folder))


def window_shown(window) -> bool:  # noqa: ANN001
    """Whether the start page may come forward when the app is ready: not a window made hidden and still so."""
    return not getattr(window, "hidden", False)


def serve_and_announce(serve: Callable[[], None], url: Callable[[], str], icon: Path) -> None:
    """The app with no window, posting due reminders itself: no page is open to do it."""
    from tessellate.core import reminder_notifier
    from tessellate.core.config import resolved_data_dir

    try:
        notifier = reminder_notifier.start(
            resolved_data_dir(), on_open=lambda: webbrowser.open(url()), icon=str(icon) if icon.is_file() else None
        )
    except Exception as exc:  # noqa: BLE001  # notifications never stop the app
        logger.warning("reminder notifications are off: %s", exc)
        notifier = None
    try:
        serve()
    finally:
        if notifier is not None:
            notifier.stop()


def port_from_env(raw: str | None = None) -> int:
    """The port the server binds, from TESSELLATE_PORT, default 8000.

    `./start.sh --port N` and `start.bat --port N` export TESSELLATE_PORT
    rather than passing an argument, because the value has to survive the
    launcher's own self-update re-exec and still reach this process. Before
    this function existed the flag was a half-kept promise: the launcher
    checked that port, opened a browser at that port, and then started a
    server that was still hardcoded to 8000.

    A junk or out-of-range value falls back to 8000 instead of raising. The
    launcher already rejects those with `--help` and exit 2, so anything
    that gets here came from the environment directly, and refusing to start
    the app over a stray variable is worse than ignoring it: the person who
    set it is not necessarily the person now trying to open their notes.
    """
    if raw is None:
        raw = os.environ.get("TESSELLATE_PORT", "")
    try:
        port = int(str(raw).strip())
    except (TypeError, ValueError):
        return 8000
    if not 1 <= port <= 65535:
        return 8000
    return port
