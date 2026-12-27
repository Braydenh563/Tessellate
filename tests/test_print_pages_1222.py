"""The printed page and the dialog that shows it (the owner, 2026-12-22: "a preview??", "it needs more options").

One builder (`frontend/js/print-pages.js`) makes the sheets the preview shows and the sheets the printer gets, for a
document, a code file and the manual. So this prints: `tests/_print_pages_live.js` drives the real app in Chromium, in the
light and the dark theme, saves each case as a PDF and says what every preview sheet shows, and the words of each PDF page
are held against its sheet's. Skipped without node, a browser or something that reads a PDF's words.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import socket
import subprocess
import sys
import time
import urllib.request
from collections import Counter
from pathlib import Path

import pytest
from tests._browsers import browser_run


ROOT = Path(__file__).resolve().parents[1]
CASES = {"a4": (210, 297), "letterReport": (215.9, 279.4), "a5Academic": (148, 210), "columns": (297, 210)}
MM = 72 / 25.4

pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="needs node")


@pytest.fixture(scope="module")
def printed(tmp_path_factory: pytest.TempPathFactory) -> dict:
    data = tmp_path_factory.mktemp("printpages-data")
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    env = {**os.environ, "PYTHONPATH": str(ROOT / "src"), "TESSELLATE_NO_AUTO_INSTALL": "1", "TESSELLATE_DATA_DIR": str(data)}
    log = (data / "server.log").open("w")
    server = subprocess.Popen([sys.executable, "-m", "uvicorn", "tessellate.api.app:create_app", "--factory", "--port", str(port)], env=env, stdout=log, stderr=subprocess.STDOUT)

    def drive(theme: str) -> dict:
        out = data / theme
        out.mkdir()
        node_env = {**env, "BASE": f"http://127.0.0.1:{port}", "SWEEPS": str(ROOT / "scratchpad" / "ui-sweeps"), "SCRATCH": str(out), "OUT": str(out), "THEME": theme}
        node_env.setdefault("PLAYWRIGHT_BROWSERS_PATH", "/opt/pw-browsers")
        node_env["NODE_PATH"] = os.pathsep.join(filter(None, [node_env.get("NODE_PATH", ""), "/opt/node22/lib/node_modules"]))
        run = browser_run(["node", str(ROOT / "tests" / "_print_pages_live.js")], capture_output=True, text=True, env=node_env, timeout=180)
        if "Executable doesn't exist" in run.stderr or "Cannot find module" in run.stderr:
            pytest.skip("needs playwright and its browser")
        assert run.returncode == 0, f"{theme}: {run.stderr[-2000:]}"
        return {**json.loads(run.stdout.strip().splitlines()[-1]), "dir": out}

    try:
        for _ in range(80):
            try:
                urllib.request.urlopen(f"http://127.0.0.1:{port}/", timeout=1)
                break
            except OSError:
                time.sleep(0.5)
        else:
            pytest.skip("the server did not come up")
        #: The first sets the password the second unlocks with, so they go one after the other.
        return {theme: drive(theme) for theme in ("light", "dark")}
    finally:
        server.terminate()
        server.wait(timeout=20)


def _pdf(path: Path) -> list[tuple[float, float, str]]:
    """Each page's width and height in points and its words, by whichever reader this machine has."""
    try:
        import pypdfium2
    except ImportError:
        if not (shutil.which("pdftotext") and shutil.which("pdfinfo")):
            pytest.skip("needs pypdfium2 or pdftotext to read a PDF's words")
        info = subprocess.run(["pdfinfo", "-f", "1", "-l", "9999", str(path)], capture_output=True, text=True, check=True).stdout
        sizes = [(float(w), float(h)) for w, h in re.findall(r"size:\s+([\d.]+) x ([\d.]+)", info)]
        text = subprocess.run(["pdftotext", "-layout", str(path), "-"], capture_output=True, text=True, check=True).stdout
        return [(*size, words) for size, words in zip(sizes, text.split("\f"), strict=False)]
    with pypdfium2.PdfDocument(path) as pdf:
        return [(*page.get_size(), page.get_textpage().get_text_range()) for page in pdf]


def _letters(text: str) -> Counter:
    """Letters and digits, uncounted by place: a PDF keeps no spaces and its reader picks its own order."""
    return Counter(re.sub(r"[\W_]+", "", text))


@pytest.mark.parametrize("theme", ["light", "dark"])
@pytest.mark.parametrize("case", [*CASES, "manual"])
def test_each_printed_page_holds_the_words_its_preview_showed(printed, theme, case):
    seen = printed[theme]["cases"][case]
    pages = _pdf(printed[theme]["dir"] / f"{case}.pdf")
    assert len(pages) == seen["count"] == len(seen["pages"])
    for number, ((*_size, words), shown) in enumerate(zip(pages, seen["pages"], strict=True), 1):
        assert _letters(words) == _letters(shown), f"{case} page {number}: printed only {_letters(words) - _letters(shown)}, shown only {_letters(shown) - _letters(words)}"


@pytest.mark.parametrize("case", CASES)
def test_the_paper_is_the_size_that_was_chosen(printed, case):
    wide, high = CASES[case]
    for width, height, _ in _pdf(printed["light"]["dir"] / f"{case}.pdf"):
        assert abs(width - wide * MM) < 1.5 and abs(height - high * MM) < 1.5


@pytest.mark.parametrize("theme", ["light", "dark"])
def test_no_heading_ends_a_page_and_no_row_or_picture_is_cut(printed, theme):
    for case in CASES:
        assert printed[theme]["cases"][case]["lonely"] == [], case
        #: A table longer than a page is the one block that runs on, between two rows.
        assert [name for name in printed[theme]["cases"][case]["split"] if "md-table-block" not in name] == [], case
    rows = [row for page in printed[theme]["rowsCut"] for row in page["seen"]]
    assert [name for name, *_ in rows if name.startswith("Thing")] == [f"Thing {n}" for n in range(1, 46)], "each row once, in order"
    assert all(pieces == 1 and inside for _, pieces, inside in rows)
    tables = [page["seen"] for page in printed[theme]["rowsCut"] if page["seen"]]
    assert len(tables) > 1 and all(page[0][0] == "Item" for page in tables[1:]), "the head is said again on each page"


@pytest.mark.parametrize("theme", ["light", "dark"])
def test_the_paper_is_ink_on_white_with_the_name_once_and_drawn_boxes(printed, theme):
    assert printed[theme]["theme"] == theme
    look = printed[theme]["look"]
    assert (look["text"], look["page"]) == ("rgb(0, 0, 0)", "rgb(255, 255, 255)")
    assert look["title"] == 1, "the name was printed as header, title and first heading"
    assert look["inputs"] == 0
    pack, charge, find, leave = look["items"]
    assert pack["box"] is None and leave["box"] is None and charge["box"] == find["box"]
    for item in (charge, find):
        assert item["marker"] == "decimal" and abs(item["top"] - item["first"]) <= 6, "the box stands on its item's first line"
    assert printed[theme]["errors"] == []


def test_a_sheet_names_its_own_line_ends_and_keeps_a_card_that_was_a_button(printed):
    assert printed["light"]["drawing"] == {"found": True, "own": True, "card": True}


def test_the_header_and_footer_say_what_was_chosen(printed):
    edges = printed["light"]["edges"]
    assert edges["usual"][0] == [["", "", ""], ["", "Page 1 of 5", ""]], "page one opens on the name, so its header does not say it again"
    assert edges["usual"][1] == [["", "Field guide", ""], ["", "Page 2 of 5", ""]]
    assert [page[1][1] for page in edges["one"]] == ["1", "2", "3", "4", "5"]
    assert [page[1][1] for page in edges["roman"]] == ["i", "ii", "iii", "iv", "v"]
    assert [page[1][1] for page in edges["letters"]] == ["a", "b", "c", "d", "e"]
    assert all(not any(slot for row in page for slot in row) for page in edges["off"])
    assert edges["first"][0] == [["", "", ""], ["", "", ""]] and edges["first"][1] == edges["usual"][1]
    assert [page[1] for page in edges["mirror"]] == [["", "", "1"], ["2", "", ""], ["", "", "3"], ["4", "", ""], ["", "", "5"]], "the outer side"
    assert edges["words"][0][0][0] == 'Say "hello" <b>' and re.search(r"\d{4}", edges["words"][0][0][2])


def test_a_range_is_read_in_order_and_an_unreadable_one_is_every_page(printed):
    everything = [0, 1, 2, 3, 4]
    assert printed["light"]["ranges"] == [everything, [1, 2], [0, 2], [3, 4], everything, everything]


def test_the_browsers_own_print_is_the_document_and_leaves_nothing_behind(printed):
    assert printed["light"]["listing"] == {"pages": 5, "left": 0}


def test_a_code_file_prints_as_its_listing(printed):
    code = printed["light"]["code"]
    assert code["first"] == ["1", "value_0 = 0"] and code["last"] == ["120", "value_119 = 119"] and code["rows"] == 120
    assert "mono" in code["font"].lower() and code["align"] == "end"


def test_a_diagram_file_prints_as_its_picture(printed):
    diagram = printed["light"]["diagram"]
    assert diagram["drawn"] is True and diagram["lines"] == 0, diagram
    assert "Unload" in diagram["words"] and "flowchart TD" not in diagram["words"]


def test_the_preview_stands_beside_the_options_and_follows_them(printed):
    dialog = printed["light"]["dialog"]
    assert dialog["beside"] == {"beside": True, "over": False}
    for name, (wide, high) in {"first": (215.9, 279.4), "a5": (148, 210)}.items():
        assert dialog[name]["size"] == [f"{wide}mm", f"{high}mm"] and abs(dialog[name]["ratio"] - high / wide) < 0.01, "the true shape of the paper"
        assert dialog[name]["fits"] is True and re.fullmatch(r"of \d+", dialog[name]["of"])
    assert dialog["a5"]["of"] != dialog["first"]["of"] and dialog["second"]["words"] != dialog["a5"]["words"]
    assert dialog["typing"] is True, "the pages wait until a typed value is entered"
    assert dialog["range"] == "of 2"


def test_a_switch_row_has_room_before_its_switch(printed):
    """The switch stood on the edge of the row's hover fill, its words against it."""
    checks = printed["light"]["dialog"]["checks"]
    assert len(checks) >= 10 and all(row["edge"] >= 6 and row["gap"] >= 6 for row in checks), checks


def test_a_format_shows_only_what_it_can_carry(printed):
    rows = printed["light"]["dialog"]["rows"]
    assert rows["pdf"]["preview"] is True and rows["pdf"]["go"].strip() == "Print"
    for words in ("Different first page", "Mirror odd and even pages", "Number format", "Black and white", "Saved sets"):
        assert words in rows["pdf"]["rows"]
    assert rows["docx"]["rows"] == ["Format", "Paper", "Orientation", "Margins", "Style"]
    assert rows["html"]["rows"] == ["Format", "Style"] and rows["md"]["rows"] == rows["txt"]["rows"] == ["Format"]
    assert all(rows[kind]["preview"] is False and rows[kind]["go"].strip() == "Download" for kind in ("docx", "html", "md", "txt"))


def test_nothing_prints_without_the_press_and_the_choices_are_kept(printed):
    dialog = printed["light"]["dialog"]
    assert (dialog["before"], dialog["after"], dialog["printed"]) == (0, 1, 2), "two pages were asked for"
    assert dialog["gone"] == [0, False], "the sheets leave the app when the print is over"
    assert dialog["kept"] == "A5" and dialog["again"] == ["148mm", "210mm"] and dialog["reset"] == ["215.9mm", "279.4mm"]


def test_the_manual_prints_whole_from_the_same_dialog(printed):
    """The shell is a window-high box, so the manual's print once held its first 900 pixels (the owner, 2026-10-12)."""
    found = printed["light"]
    pages = [words for *_, words in _pdf(found["dir"] / "manual.pdf")]
    assert len(pages) > 50 and any(re.sub(r"\s", "", found["lastTopic"]) in re.sub(r"\s", "", words) for words in pages[-4:])
    assert found["manualRows"][0] == "Pages" and "Comments" not in found["manualRows"]
    assert found["manualStays"] == [False, True], "Escape closes the print dialog and not the manual under it"


def test_the_desktop_window_saves_and_sends_by_itself(printed):
    desk = printed["light"]["desk"]
    assert desk["quiet"] == 0, "opening the dialog asks for nothing to be printed"
    assert desk["rows"][1:4] == ["Printer", "Copies", "Both sides"], desk["rows"]
    assert "Printer" in desk["windows"] and "Copies" not in desk["windows"], "Windows' own window asks for copies itself"
    sent, saved, refused = desk["asked"]
    paper = {"width": 148, "height": 210}  # the size kept from the last print; a Reset that was then cancelled is not kept
    assert sent["to"] == "/desktop/print" and sent["body"] == {**paper, "printer": "Study", "copies": 1, "sides": "long", "colour": True}
    assert saved["to"] == "/desktop/print/pdf" and saved["body"].items() >= paper.items() and saved["body"]["filename"].endswith(".pdf")
    assert refused["body"]["printer"] == "Hall"
    assert min(ask["sheets"] for ask in desk["asked"]) > 0, "the sheets were up when the window was asked"
    assert (desk["browser"], desk["left"]) == (0, 0), "the browser's own print was never called, and the sheets came out again"
