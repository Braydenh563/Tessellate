"""WebView2's own printing, for the desktop window on Windows (see `print_hook` for why).

`PrintToPdfAsync` writes a file and `PrintAsync` sends to a named printer; neither puts up a window. Both belong to the
window's UI thread, so they are started there (`Invoke`) and waited for here, on the request's thread. The paper is told in
inches, upright, with the way it lies beside it, and every margin is nought: the page's sheets are the whole paper and carry
their own margins (`print-pages.js`). `packaging/print_check.py` proves the PDF half on a Windows runner.
"""

from __future__ import annotations

import logging
import time
from pathlib import Path

from tessellate.core.print_hook import Job, Paper, PrintFailed

logger = logging.getLogger(__name__)

MM_PER_INCH = 25.4
#: A long manual takes its time; a web view that has not answered by now will not.
WAIT_SECONDS = 180.0
SIDES = {"one": "OneSided", "long": "TwoSidedLongEdge", "short": "TwoSidedShortEdge"}


def _kinds():
    """WebView2's own names (pywebview has loaded the library by the time a window exists)."""
    from Microsoft.Web.WebView2 import Core  # type: ignore[import-not-found]

    return Core


def _delegate(work):  # noqa: ANN001, ANN202
    from System import Action  # type: ignore[import-not-found]

    return Action(work)


def _printer_settings():
    """Windows' list of printers (`System.Drawing` is loaded with pywebview's window)."""
    from System.Drawing.Printing import PrinterSettings  # type: ignore[import-not-found]

    return PrinterSettings


class WebViewPrinter:
    def __init__(self, window) -> None:  # noqa: ANN001
        self._window = window

    def _on_ui(self, work):  # noqa: ANN001, ANN202
        """`work(core)` on the window's own thread, with what it answers or raises brought back here."""
        form = self._window.native
        if form is None:
            raise PrintFailed("The window is not ready yet. Try again in a moment.")
        answer: dict = {}

        def run() -> None:
            try:
                answer["value"] = work(form.webview.CoreWebView2)
            except Exception as error:  # noqa: BLE001 - raised again on the thread that asked
                answer["error"] = error

        form.Invoke(_delegate(run))
        if "error" in answer:
            raise answer["error"]
        return answer.get("value")

    def _settings(self, core, paper: Paper):  # noqa: ANN001, ANN202
        kinds = _kinds()
        settings = core.Environment.CreatePrintSettings()
        lies = paper.width > paper.height
        settings.Orientation = getattr(kinds.CoreWebView2PrintOrientation, "Landscape" if lies else "Portrait")
        settings.PageWidth = min(paper.width, paper.height) / MM_PER_INCH
        settings.PageHeight = max(paper.width, paper.height) / MM_PER_INCH
        settings.MarginTop = settings.MarginBottom = settings.MarginLeft = settings.MarginRight = 0.0
        settings.ScaleFactor = 1.0
        settings.ShouldPrintBackgrounds = True
        settings.ShouldPrintHeaderAndFooter = False
        return settings

    @staticmethod
    def _finished(task):  # noqa: ANN001, ANN205
        until = time.monotonic() + WAIT_SECONDS
        while not task.IsCompleted:
            if time.monotonic() > until:
                raise PrintFailed("The page took too long to print.")
            time.sleep(0.05)
        if task.IsFaulted or task.IsCanceled:
            logger.warning("the web view's print failed: %s", task.Exception)
            raise PrintFailed("The page could not be printed.")
        return task.Result

    def printers(self) -> dict:
        self._on_ui(lambda core: core.Environment.CreatePrintSettings())  # a runtime too old to print says so here
        kind = _printer_settings()
        names = [str(name) for name in kind.InstalledPrinters]
        usual = str(kind().PrinterName)
        return {"printers": names, "default": usual if usual in names else (names[0] if names else "")}

    def pdf(self, target: Path, paper: Paper) -> None:
        task = self._on_ui(lambda core: core.PrintToPdfAsync(str(target), self._settings(core, paper)))
        if not self._finished(task) or not target.is_file():
            raise PrintFailed("The PDF could not be written.")

    def send(self, job: Job, paper: Paper) -> None:
        kinds = _kinds()

        def start(core):  # noqa: ANN001, ANN202
            settings = self._settings(core, paper)
            settings.PrinterName = job.printer
            settings.Copies = job.copies
            settings.Duplex = getattr(kinds.CoreWebView2PrintDuplex, SIDES[job.sides])
            settings.ColorMode = getattr(kinds.CoreWebView2PrintColorMode, "Color" if job.colour else "Grayscale")
            settings.MediaSize = kinds.CoreWebView2PrintMediaSize.Custom
            return core.PrintAsync(settings)

        status = self._finished(self._on_ui(start))
        if status == kinds.CoreWebView2PrintStatus.PrinterUnavailable:
            raise PrintFailed(f"{job.printer} is not answering. Check that it is on, or choose another printer.")
        if status != kinds.CoreWebView2PrintStatus.Succeeded:
            raise PrintFailed(f"{job.printer} would not take the print.")
