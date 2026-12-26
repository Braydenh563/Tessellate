"""Printing for the desktop window, registered by the launcher that owns it.

The owner, 2026-12-22: pressing Print in the desktop window puts up Windows' own print window, which the app can neither
dress nor add to. The web view can print without it: WebView2 writes a PDF to a path, and sends a page to a named printer
with the copies and sides it is told. As with full screen (`window_hook`), only the process that owns the window can ask,
so the launcher registers a printer here, `/desktop/print` uses it, and the page's own dialog offers what it can do. With
none registered (a browser, a phone, a Mac or Linux window) the page prints as any page does.

The page puts its sheets up and asks; nothing here ever starts a print by itself.
"""

from __future__ import annotations

import logging
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

logger = logging.getLogger(__name__)


class PrintFailed(Exception):
    """The web view or the printer said no; the text is for the person who pressed Print."""


@dataclass(frozen=True)
class Paper:
    """The sheet the page has laid its text on, in millimetres, as it is seen (a landscape sheet is wider than tall)."""

    width: float
    height: float


@dataclass(frozen=True)
class Job:
    """What a print sent to a named printer is told."""

    printer: str
    copies: int = 1
    sides: str = "one"  # one, long (turned as a book is), short (turned as a notepad is)
    colour: bool = True


class Printer(Protocol):
    def printers(self) -> dict:
        """What the page may offer: the printers' names and which is the usual one."""

    def pdf(self, target: Path, paper: Paper) -> None:
        """Write the page there."""

    def send(self, job: Job, paper: Paper) -> None:
        """Send the page to a named printer."""


_printer: Printer | None = None
#: The web view takes one print at a time.
_busy = threading.Lock()


def set_printer(printer: Printer | None) -> None:
    """Register the window's printer (None removes it)."""
    global _printer
    _printer = printer


def state() -> dict:
    """What the page's dialog may offer. A window that cannot answer is a window without one."""
    printer = _printer
    if printer is not None:
        try:
            return {"available": True, **printer.printers()}
        except Exception:  # noqa: BLE001 - reported to the page as "not available"
            logger.exception("the window's printers could not be read")
    return {"available": False, "printers": [], "default": ""}


def _alone(work) -> None:  # noqa: ANN001
    if not _busy.acquire(blocking=False):
        raise PrintFailed("Another print is still being made. Try again when it is done.")
    try:
        work()
    finally:
        _busy.release()


def _registered() -> Printer:
    if _printer is None:
        raise PrintFailed("This window cannot print by itself.")
    return _printer


def pdf(target: Path, paper: Paper) -> None:
    """The page as it stands, written to `target` as a PDF."""
    printer = _registered()
    _alone(lambda: printer.pdf(target, paper))


def send(job: Job, paper: Paper) -> None:
    """The page as it stands, sent to a printer."""
    printer = _registered()
    _alone(lambda: printer.send(job, paper))
