"""The desktop window's own printing, in the real web view on Windows (`core/webview_print.py`).

    python packaging/print_check.py [--printer NAME --file PATH]

Puts up a pywebview window with two sheets in it, as the print dialog does, and asks the app's own printer for a PDF: an upright
A4, then an A5 lying on its side. Each must be two pages of the paper asked for. With `--printer`, the sheets are sent there too;
`--file` is the file that printer writes (a "Microsoft Print To PDF" printer on a file port), so the print is seen to arrive.
Nothing else in the repository can run this: WebView2 is Windows only. Exit code 0 when all of it held.
"""

from __future__ import annotations

import argparse
import re
import sys
import tempfile
import threading
import time
import traceback
from pathlib import Path

import webview

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from tessellate.core import print_hook  # noqa: E402
from tessellate.core.print_hook import Job, Paper  # noqa: E402
from tessellate.core.webview_print import MM_PER_INCH, WebViewPrinter  # noqa: E402

SHEETS = [Paper(210, 297), Paper(210, 148)]


def _page(paper: Paper) -> str:
    size = f"width:{paper.width}mm;height:{paper.height}mm"
    sheets = "".join(f'<div style="{size};box-sizing:border-box;break-after:page;border:1mm solid #357">Sheet {n}</div>' for n in (1, 2))
    return f"<!doctype html><style>@page{{size:{paper.width}mm {paper.height}mm;margin:0}}body{{margin:0}}div:last-child{{break-after:auto}}</style>{sheets}"


def _boxes(data: bytes) -> list[tuple[float, float]]:
    """The size of each page of a PDF, in millimetres."""
    out = []
    for box in re.findall(rb"/MediaBox\s*\[\s*([\d.\s-]+)\]", data):
        x0, y0, x1, y1 = (float(n) for n in box.split())
        out.append((round((x1 - x0) / 72 * MM_PER_INCH, 1), round((y1 - y0) / 72 * MM_PER_INCH, 1)))
    return out


def _held(boxes: list[tuple[float, float]], paper: Paper) -> bool:
    return len(boxes) == 2 and all(abs(w - paper.width) < 1 and abs(h - paper.height) < 1 for w, h in boxes)


def _printed(path: Path, seconds: float = 30) -> bytes:
    """What the printer wrote at `path`, once it is done: the spooler makes the file first and holds it shut while it writes."""
    until = time.monotonic() + seconds
    while True:
        try:
            data = path.read_bytes()
        except (FileNotFoundError, PermissionError):
            data = b""
        if b"%%EOF" in data[-1024:]:
            return data
        if time.monotonic() >= until:
            return b""
        time.sleep(0.5)


def _drive(window, args, failures: list[str]) -> None:  # noqa: ANN001
    try:
        print("the window's printers:", print_hook.state())
        if not print_hook.state()["available"]:
            failures.append("the window says it cannot print")
            return
        for paper in SHEETS:
            window.load_html(_page(paper))
            time.sleep(2)
            target = Path(tempfile.mkdtemp()) / "sheets.pdf"
            print_hook.pdf(target, paper)
            boxes = _boxes(target.read_bytes())
            print(f"PDF of {paper}: {boxes}")
            if not _held(boxes, paper):
                failures.append(f"a PDF of {paper} came out as {boxes}")
        if args.printer:
            print_hook.send(Job(args.printer, copies=1), SHEETS[-1])
            arrived = _printed(args.file)
            print(f"sent to {args.printer}: {len(arrived)} bytes at {args.file}, pages {_boxes(arrived)}")
            if not arrived:
                failures.append(f"nothing arrived at {args.printer}")
    except Exception:  # noqa: BLE001 - a check: whatever went wrong is the answer
        failures.append(traceback.format_exc())
    finally:
        window.destroy()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--printer")
    parser.add_argument("--file", type=Path)
    args = parser.parse_args()
    if args.printer and not args.file:
        parser.error("--printer needs --file, to see the print arrive")
    failures: list[str] = []
    window = webview.create_window("Print check", html=_page(SHEETS[0]))
    print_hook.set_printer(WebViewPrinter(window))
    window.events.loaded += lambda: started.is_set() or (started.set(), threading.Thread(target=_drive, args=(window, args, failures), daemon=True).start())
    started = threading.Event()
    webview.start()
    if not started.is_set():
        failures.append("the window never loaded")
    print("\n".join(failures) or "The window's own printing holds.")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
