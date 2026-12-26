"""Source text: the rules are lifted from the stylesheet and printed alone, since the real page is printed by its own test.

The rules that take the app away when a print is on, as a PDF Chromium makes from them (LEDGER L915).

The app shell is a viewport-high box with its overflow hidden, so the printer once got the first 900 px of the manual and nothing
past it (owner, 2026-10-12: "only prints one page"). The manual prints as sheets now, by the documents' dialog, and
`test_print_pages_1222.py` prints the real one. This is the small proof of the rules themselves: a page shaped like the app (a
clipped shell, an open dialog, a band beside the body) with the sheets in it is saved as a PDF, which must hold every sheet and
none of the shell. Skipped where Playwright and its browser are not installed, as the other browser-backed tests here are.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from tests._browsers import browser_run

ROOT = Path(__file__).resolve().parent.parent
CSS = (ROOT / "frontend" / "css" / "print-lazy.css").read_text(encoding="utf-8")
SHEETS = 12
LAST = f"Sheet {SHEETS} closing line"

#: The app's own clipping, reduced to the rules that cut the old print off.
SHELL_CSS = """
html, body { height: 100%; margin: 0; overflow: hidden; }
body.modal-open { overflow: hidden; }
.app-shell { height: 100vh; overflow: hidden; }
.modal-overlay { position: fixed; inset: 0; overflow: hidden; display: flex; background: rgba(0,0,0,.4); }
.modal-card { max-height: 90vh; overflow: auto; display: flex; flex-direction: column; }
"""


def _page() -> str:
    room = "--print-w: 210mm; --print-h: 297mm; --print-t: 20mm; --print-b: 20mm; --print-l: 20mm; --print-r: 20mm;"
    sheets = "".join(
        f'<div class="print-page" style="{room}"><div class="print-window"><div class="print-flow">'
        + f"<p>Sheet {n} opens.</p><p>{LAST if n == SHEETS else ''}</p></div></div></div>"
        for n in range(1, SHEETS + 1)
    )
    return (
        f"<style>@page {{ size: 210mm 297mm; margin: 0; }} {SHELL_CSS}{CSS}</style>"
        '<body class="modal-open printing-pages"><div class="app-shell">The app shell: SHELLONLY marker</div>'
        '<div class="modal-overlay"><div class="card modal-card">SHELLONLY dialog</div></div>'
        f'<div class="print-paper">{sheets}</div></body>'
    )


def _print_to_pdf(tmp_path: Path) -> bytes:
    pdf = tmp_path / "manual.pdf"
    script = f"""
const {{ chromium }} = require('playwright');
(async () => {{
  const browser = await chromium.launch();
  const page = await browser.newPage();
  await page.setContent({json.dumps(_page())});
  await page.pdf({{ path: {json.dumps(str(pdf))}, preferCSSPageSize: true }});
  await browser.close();
}})().catch((e) => {{ console.error(String(e)); process.exit(1); }});
"""
    node = shutil.which("node") or "/opt/node22/bin/node"
    run = browser_run(
        [node, "-e", script], capture_output=True, text=True, timeout=90,
        env={"NODE_PATH": "/opt/node22/lib/node_modules", "PLAYWRIGHT_BROWSERS_PATH": "/opt/pw-browsers",
             "PATH": "/usr/bin:/bin:/usr/local/bin:/opt/node22/bin", "HOME": str(tmp_path)},
    )
    if "Executable doesn't exist" in run.stderr or "Cannot find module" in run.stderr or not Path(node).exists():
        pytest.skip("needs playwright and its browser")
    assert run.returncode == 0, run.stderr[-1500:]
    return pdf.read_bytes()


def test_a_print_holds_every_sheet_on_a_page_of_its_own_and_none_of_the_shell(tmp_path):
    data = _print_to_pdf(tmp_path)
    pages = len(re.findall(rb"/Type\s*/Page[^s]", data))
    assert pages == SHEETS, f"{SHEETS} sheets printed as {pages} pages"
    pdftotext = shutil.which("pdftotext")
    if pdftotext:
        (tmp_path / "m.pdf").write_bytes(data)
        text = subprocess.run([pdftotext, "-layout", str(tmp_path / "m.pdf"), "-"], capture_output=True, text=True, check=True).stdout
        assert LAST in text, "the last sheet was cut off"
        assert "SHELLONLY" not in text, "the app shell was printed"


def test_without_the_print_block_the_shell_clips_the_print(tmp_path):
    """The check's own control: the same page with the print rules removed prints the shell alone, so the test above can fail."""
    global CSS
    kept = CSS
    try:
        CSS = re.sub(r"@media print \{.*\}\s*$", "", CSS, flags=re.S)
        data = _print_to_pdf(tmp_path)
    finally:
        CSS = kept
    assert len(re.findall(rb"/Type\s*/Page[^s]", data)) < 5
