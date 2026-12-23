"""The desktop window prints with no print window of Windows' own (the owner, 2026-12-22, w-print-1222).

The launcher registers WebView2's own printing (`core/webview_print.py`), `/desktop/print` uses it, and the print dialog offers
Save as PDF, the printers, copies and both sides when it is there. The window here is a stand-in shaped as pywebview's is (a form
with `Invoke` and a `webview`); `packaging/print_check.py` drives the real one on a Windows runner.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from types import ModuleType, SimpleNamespace

import pytest

from tessellate.core import print_hook, webview_print
from tessellate.core.print_hook import Job, Paper, PrintFailed

A4 = {"width": 210, "height": 297}


class Task:
    IsCanceled = False
    Exception = "why"

    def __init__(self, result=None, faulted=False):
        self.Result, self.IsFaulted, self.polls = result, faulted, 0

    @property
    def IsCompleted(self):
        self.polls += 1
        return self.polls > 2


class Core:
    """A CoreWebView2 that writes down what it was told, and that every call came through the window's own thread."""

    def __init__(self, form):
        self.form, self.told, self.result, self.write = form, [], "Succeeded", True
        self.Environment = SimpleNamespace(CreatePrintSettings=SimpleNamespace)

    def PrintToPdfAsync(self, path, settings):
        assert self.form.inside
        self.told.append(settings)
        if self.write:
            Path(path).write_bytes(b"%PDF-1.7 stand-in")
        return Task(self.write)

    def PrintAsync(self, settings):
        assert self.form.inside
        self.told.append(settings)
        return Task(self.result)


class Form:
    inside = False

    def __init__(self):
        self.webview = SimpleNamespace(CoreWebView2=Core(self))

    def Invoke(self, work):
        self.inside = True
        work()
        self.inside = False


class PrinterSettings:
    InstalledPrinters = ("Study", "Hall")
    PrinterName = "Hall"


def _names(*names):
    return SimpleNamespace(**{name: name for name in names})


@pytest.fixture
def core(monkeypatch):
    monkeypatch.setattr(webview_print, "_delegate", lambda work: work)
    monkeypatch.setattr(webview_print, "_printer_settings", lambda: PrinterSettings)
    monkeypatch.setattr(webview_print, "_kinds", lambda: SimpleNamespace(
        CoreWebView2PrintOrientation=_names("Portrait", "Landscape"),
        CoreWebView2PrintDuplex=_names("OneSided", "TwoSidedLongEdge", "TwoSidedShortEdge"),
        CoreWebView2PrintColorMode=_names("Color", "Grayscale"),
        CoreWebView2PrintMediaSize=_names("Custom"),
        CoreWebView2PrintStatus=_names("Succeeded", "PrinterUnavailable", "OtherError"),
    ))
    form = Form()
    print_hook.set_printer(webview_print.WebViewPrinter(SimpleNamespace(native=form)))
    yield form.webview.CoreWebView2
    print_hook.set_printer(None)


def test_with_no_window_the_page_is_told_to_print_as_a_browser_does(client):
    state = client.get("/desktop/print")
    saved = client.post("/desktop/print/pdf", json={**A4, "filename": "a.pdf"})
    sent = client.post("/desktop/print", json={**A4, "printer": "Study"})
    assert state.json() == {"available": False, "printers": [], "default": ""}
    assert (saved.status_code, sent.status_code) == (409, 409)


def test_a_window_that_cannot_answer_is_a_window_without_a_printer(client, core):
    core.form.webview.CoreWebView2 = None  # not loaded yet, or the old renderer
    state = client.get("/desktop/print")
    assert state.json()["available"] is False


def test_the_printers_and_the_usual_one_are_named(client, core):
    state = client.get("/desktop/print")
    assert state.json() == {"available": True, "printers": ["Study", "Hall"], "default": "Hall"}
    assert core.told == []


def test_a_pdf_goes_to_the_exports_folder_on_the_page_s_own_paper(client, core):
    first = client.post("/desktop/print/pdf", json={"width": 297, "height": 210, "filename": "../Field/guide.pdf"})
    assert first.status_code == 200, first.text
    saved = first.json()
    kept = client.get(f"/files/exports/{saved['filename']}")
    assert kept.content == b"%PDF-1.7 stand-in" and saved["bytes"] == len(kept.content)
    told = core.told[0]
    assert (told.Orientation, round(told.PageWidth, 2), round(told.PageHeight, 2)) == ("Landscape", 8.27, 11.69)
    assert (told.MarginTop, told.MarginLeft, told.ScaleFactor) == (0, 0, 1)
    assert told.ShouldPrintBackgrounds is True and told.ShouldPrintHeaderAndFooter is False
    second = client.post("/desktop/print/pdf", json={"width": 297, "height": 210, "filename": "../Field/guide.pdf"}).json()
    assert second["path"] != saved["path"], "a second PDF of the same name never goes over the first"


def test_a_pdf_that_could_not_be_written_is_said_and_leaves_nothing(client, core):
    core.write = False
    answer = client.post("/desktop/print/pdf", json={**A4, "filename": "never.pdf"})
    assert answer.status_code == 409 and answer.json()["detail"] == "The PDF could not be written."
    exports = client.get("/files/exports")
    assert "never" not in exports.text


def test_a_print_is_told_its_printer_copies_sides_and_colour(client, core):
    body = {**A4, "printer": "Study", "copies": 3, "sides": "long", "colour": False}
    answer = client.post("/desktop/print", json=body)
    assert answer.json() == {"sent": "Study"}
    told = core.told[0]
    assert (told.PrinterName, told.Copies, told.Duplex, told.ColorMode, told.MediaSize) == ("Study", 3, "TwoSidedLongEdge", "Grayscale", "Custom")
    assert (told.Orientation, round(told.PageWidth, 2), round(told.PageHeight, 2)) == ("Portrait", 8.27, 11.69)


def test_a_printer_that_is_gone_or_silent_is_said_by_name(client, core):
    gone = client.post("/desktop/print", json={**A4, "printer": "Attic"})
    assert gone.status_code == 409 and core.told == []
    core.result = "PrinterUnavailable"
    silent = client.post("/desktop/print", json={**A4, "printer": "Study"})
    assert silent.status_code == 409 and silent.json()["detail"].startswith("Study is not answering")


def test_one_print_at_a_time(core):
    printer = SimpleNamespace(pdf=lambda target, paper: print_hook.send(Job("Study"), Paper(210, 297)), send=lambda job, paper: None)
    print_hook.set_printer(printer)
    with pytest.raises(PrintFailed, match="Another print"):
        print_hook.pdf(Path("x.pdf"), Paper(210, 297))
    print_hook.send(Job("Study"), Paper(210, 297))  # the refusal let go of the turn


def test_a_faulted_task_is_a_refusal_in_plain_words():
    with pytest.raises(PrintFailed, match="could not be printed"):
        webview_print.WebViewPrinter._finished(Task(faulted=True))


def test_the_print_check_waits_for_the_spooler_to_let_go(monkeypatch):
    """CI, 2026-12-23: the file was there with a size while the spooler still held it shut, and the check failed on reading it."""
    monkeypatch.setitem(sys.modules, "webview", ModuleType("webview"))
    spec = importlib.util.spec_from_file_location("print_check", Path(__file__).parents[1] / "packaging" / "print_check.py")
    check = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(check)
    clock = SimpleNamespace(now=0.0)
    clock.monotonic, clock.sleep = lambda: clock.now, lambda s: setattr(clock, "now", clock.now + s)
    monkeypatch.setattr(check, "time", clock)
    answers = [FileNotFoundError(), PermissionError(13, "denied"), b"%PDF-1.7 half", b"%PDF-1.7 whole %%EOF\r\n"]

    def read():
        answer = answers.pop(0) if len(answers) > 1 else answers[0]
        if isinstance(answer, Exception):
            raise answer
        return answer

    assert check._printed(SimpleNamespace(read_bytes=read)).startswith(b"%PDF-1.7 whole")
    answers[:] = [PermissionError(13, "denied")]
    assert check._printed(SimpleNamespace(read_bytes=read)) == b"" and clock.now >= 30
