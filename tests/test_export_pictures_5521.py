"""Source text: only the last tests read files as text, to find a save no row here knows; the rest read saved bytes.

Every picture and file the app saves (L-general-5521).

The owner, 2026-12-23: a saved chart or diagram came without its title or its labels. The card on the page holds the title,
the total and the values round the drawing, and the file held the drawing alone. `tests/_export_pictures_live.js` drives the
real app in Chromium, in light and dark, saves each thing through its own button and reads the file: an SVG is parsed and
its words measured, a PNG's pixels are read. One row of `WAYS` for each way out; the last test fails when a file gains a
save that no row knows. Skipped without node or a browser.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import socket
import sqlite3
import subprocess
import sys
import time
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest
from tests._browsers import browser_run


ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "frontend" / "js"
pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="needs node")

HOURS = "Hours \u8a18\u9332 & rest"
#: way out -> (file name, words the picture must hold beside what it draws)
PICTURES = {
    "chart-chat": ("Notes per category, 2026.png", ["Notes per category, 2026", "61 in all", "24", "8", "Household paperwork", "Work and clients", "Notes", "Category"]),
    "chart-line": ("Notes per month, 2026.png", ["Notes per month, 2026", "Dec 26", "167", "Notes", "Month"]),
    "chart-two": ("Blood pressure.png", ["Blood pressure", "Higher number", "Lower number", "128/82", "Day"]),
    "chart-pie": ("Notes by category.png", ["Notes by category", "Reading and research 20%"]),
    "maker-png": (f"{HOURS}.png", [HOURS, "Monday morning", "Day", "Hours", "5"]),
    "maker-svg": (f"{HOURS}.svg", [HOURS, "Monday morning", "Day", "Hours", "5"]),
    "maker-untitled": ("Chart.svg", ["Mon", "Tue"]),
    "diagram-png": ("Order desk.png", ["Order desk", "Collect", "Sort", "Post"]),
    "diagram-svg": ("Order desk.svg", ["Order desk", "Collect", "Sort", "Post"]),
    "diagram-own": ("Order desk.svg", ["How orders move", "Collect"]),
    "diagram-sequence": ("Greeting.png", ["Greeting", "Hello"]),
    "diagram-fence": ("How an order moves.svg", ["How an order moves", "Collect"]),
    "diagram-nameless": ("Flowchart.svg", ["Collect", "Sort", "Post"]),
    "sketch": ("Garden layout.png", ["Garden layout"]),
    "graph": ("Graph.png", ["Graph", "Work 2", "Home 1"]),
    "statistics": ("Statistics 2026-03-01 to 2026-03-20.png", ["Statistics", "Notes by day", "Day", "Words"]),
    "statistics-year": ("Statistics 2026-01-05 to 2026-06-30.png", ["Statistics", "Notes on each day", "Mar", "Less", "More"]),
    "board-png": ("Launch plan.png", ["Launch plan", "First box", "Second box"]),
    "board-jpg": ("Launch plan.jpg", ["Launch plan", "First box", "Second box"]),
    "board-webp": ("Launch plan.webp", ["Launch plan", "First box", "Second box"]),
    "board-svg": ("Launch plan.svg", ["Launch plan", "First box", "Second box"]),
    "board-switched-off": ("Launch plan.svg", ["First box", "Second box"]),
}
#: way out -> (file name, what its text or its parts must hold)
FILES = {
    "maker-csv": (f"{HOURS}.csv", "Day,Hours\n"),
    "table": ("Trip costs.csv", '"Train","40"'),
    "chat": ("\u65c5\u884c plans.md", "# \u65c5\u884c plans\n"),
    "word": ("Quarter-plan.docx", '<w:pStyle w:val="Title"/></w:pPr><w:r><w:t xml:space="preserve">Quarter plan<'),
    "board-html": ("Launch plan.html", ">Launch plan</text>"),
    "board-pdf": ("Launch plan.pdf", ""),
    "board-folder": ("Launch plan.zip", ">Launch plan</text>"),
}


@pytest.fixture(scope="module")
def saved(tmp_path_factory: pytest.TempPathFactory) -> dict:
    data = tmp_path_factory.mktemp("exports-data")
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    env = {**os.environ, "PYTHONPATH": str(ROOT / "src"), "TESSELLATE_NO_AUTO_INSTALL": "1", "TESSELLATE_DATA_DIR": str(data)}
    log = (data / "server.log").open("w")
    server = subprocess.Popen([sys.executable, "-m", "uvicorn", "tessellate.api.app:create_app", "--factory", "--port", str(port)], env=env, stdout=log, stderr=subprocess.STDOUT)

    def drive(theme: str, **more: str) -> dict:
        out = data / (theme + more.get("ONLY", ""))
        out.mkdir()
        node_env = {**env, "BASE": f"http://127.0.0.1:{port}", "SWEEPS": str(ROOT / "scratchpad" / "ui-sweeps"), "SCRATCH": str(out), "OUT": str(out), "THEME": theme, **more}
        node_env.setdefault("PLAYWRIGHT_BROWSERS_PATH", "/opt/pw-browsers")
        node_env["NODE_PATH"] = os.pathsep.join(filter(None, [node_env.get("NODE_PATH", ""), "/opt/node22/lib/node_modules"]))
        run = browser_run(["node", str(ROOT / "tests" / "_export_pictures_live.js")], capture_output=True, text=True, env=node_env, timeout=180)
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
        #: The first sets the password and writes the notes, which are then dated on four days of one month.
        drive("light", ONLY="none", SEED="1")
        with sqlite3.connect(data / "tessellate.db", timeout=20) as db:
            for n, (note,) in enumerate(db.execute("select id from entries order by id").fetchall()):
                db.execute("update entries set created_at = ? where id = ?", (f"2026-03-{3 + n * 4:02d} 10:00:00.000000", note))
        with ThreadPoolExecutor(2) as both:
            return dict(zip(("light", "dark"), both.map(drive, ("light", "dark")), strict=True))
    finally:
        server.terminate()
        server.wait(timeout=20)


themes = pytest.mark.parametrize("theme", ["light", "dark"])


@themes
@pytest.mark.parametrize("way", PICTURES)
def test_a_saved_picture_has_its_title_its_labels_and_its_name(saved, theme, way):
    got = saved[theme][way]
    name, words = PICTURES[way]
    assert got.get("saved") == 1, got
    assert got["filename"] == name
    drawn = got.get("drawing") or got
    assert not [word for word in words if word not in drawn["texts"]], drawn["texts"]
    assert drawn["clipped"] == [] and drawn["clash"] == []


@themes
@pytest.mark.parametrize("way", [way for way, (name, _) in PICTURES.items() if not name.endswith(".svg")])
def test_a_saved_picture_has_a_ground_and_margins_and_is_sharp(saved, theme, way):
    got = saved[theme][way]
    assert got["ground"][3] == 255, "no ground of its own"
    assert (sum(got["ground"][:3]) < 200) is (theme == "dark")
    #: The outer eight pixels are the ground on every side (a lossy file's are near it), and the title's band is not empty.
    assert got["rim"] == 0
    assert got["ink"] > 1500 and got["far"] > 130
    if way != "sketch":  # as many pixels as it was drawn with
        box = got["drawing"]["box"]
        assert got["w"] >= 2 * box[2] and got["h"] >= 2 * box[3]


@themes
@pytest.mark.parametrize("way", FILES)
def test_a_saved_file_says_what_it_is(saved, theme, way):
    got = saved[theme][way]
    name, holds = FILES[way]
    assert got.get("saved") == 1, got
    assert got["filename"] == name
    path = saved[theme]["dir"] / f"{way}.{name.rsplit('.', 1)[1]}"
    if way == "word":
        text = zipfile.ZipFile(path).read("word/document.xml").decode()
    elif way == "board-folder":
        files = zipfile.ZipFile(path)
        text = files.read(next(n for n in files.namelist() if n.endswith(".svg"))).decode()
        assert [n for n in files.namelist() if n.endswith(".png")]
    else:
        text = "" if way == "board-pdf" else got["text"].replace("\r\n", "\n")
    assert holds in text


@themes
def test_no_title_is_made_up_and_the_board_s_switch_takes_its_own_off(saved, theme):
    got = saved[theme]
    assert "Chart" not in got["maker-untitled"]["texts"]
    assert "Flowchart" not in got["diagram-nameless"]["texts"]
    assert "Order desk" not in got["diagram-own"]["texts"], "its own title is the one it has"
    assert "Launch plan" not in got["board-switched-off"]["texts"]
    #: The dialog says the size the file will be, its title counted.
    png = got["board-png"]
    assert png["said"] == f"{png['w']:,} \u00d7 {png['h']:,} px"
    assert got["board-switched-off"]["said"] != png["said"]
    assert [error for error in got["errors"] if "serviceWorker" not in error] == []


#: Every file that saves something, and what is in it: a row above, or why it needs no frame.
SAVES = {
    "ask-chart.js": "maker-csv; pictures go through chart-picture.js",
    "chart-picture.js": "chart-*, maker-*",
    "statistics-save.js": "statistics, statistics-year (its spreadsheet has a Section column)",
    "diagram-embed.js": "diagram-*",
    "graph-minimap.js": "graph",
    "sketch-host.js": "sketch",
    "table-block.js": "table",
    "navigation.js": "code: under its heading's name",
    "chat-copy.js": "a chat as text, under its own title (tests/test_chat_copy_3658.py)",
    "documents-word.js": "word",
    "whiteboard-export.js": "board-*",
    "whiteboard-interchange.js": "text of a board, named by wbExportFileName",
    "whiteboard-map-more.js": "one branch as Markdown, its topic the heading",
    "whiteboard-convert.js": "a board as PlantUML, named by wbExportFileName",
    "whiteboard-history.js": "a board's settings, named by wbExportFileName",
    "whiteboard-ink-replay.js": "a moving picture of the ink as it was drawn, named by wbExportFileName: no frame is wrapped round a film",
    "whiteboard-library.js": "a library of shapes, under its own name",
    "documents-export.js": "a document as a web page: its title line is on the page unless its text opens on one",
    "look-picture.js": "a picture of a look itself, read back by the app: its name says so",
    "lightbox-read.js": "the words read from a picture, under the picture's name",
    "attachment-actions.js": "an attached file as it was given, not a picture of something in the app",
    "documents-dictionary.js": "the writing dictionary, a list of words",
    "private-spaces.js": "a space, under its own name",
    "library-cards.js": "the activity list, a spreadsheet",
    "library-selectbars.js": "bookmarks, in the browsers' own format",
    "diag-report.js": "diagnostics",
    "web-copy.js": "notes as one web page, under the name asked for: the page opens on its title",
    "settings-controls-data.js": "a backup",
    "settings-late.js": "the support bundle",
    "skills.js": "saveFile itself, and settings as JSON",
}


def test_every_file_that_saves_is_known_here():
    found = {path.name for path in JS.glob("*.js") if re.search(r"(?<![\w.])saveFile\(", re.sub(r"(?m)^\s*//.*$", "", path.read_text(encoding="utf-8")))}
    print(sorted(found - set(SAVES)))
    assert sorted(found - set(SAVES)) == []
    assert sorted(set(SAVES) - found) == []


def test_one_frame_for_every_picture():
    """Only picture-frame.js turns a drawing into a picture to save: an exporter with a canvas of its own is a second frame."""
    #: A photograph put in another format, or onto a board: nothing in the app was drawn.
    converts = {"attachment-actions.js", "documents-word.js", "sketch-host.js", "web-copy.js",
                #: A look's swatches over the bit rows it is read back from: a frame would not be read back.
                "look-picture.js"}
    second = {path.name for path in JS.glob("*.js") if path.name in SAVES and re.search(r"\.toBlob\(", path.read_text(encoding="utf-8"))}
    assert sorted(second - converts) == []


def test_no_file_name_drops_the_letters_of_another_script():
    """A name cut to `\\w` loses every letter that is not ASCII: a map called in Japanese was saved as "mindmap.md"."""
    cut = [f"{path.name}: {line.strip()[:120]}" for path in JS.glob("*.js") for line in path.read_text(encoding="utf-8").splitlines() if "saveFile(" in line and "[^\\w" in line]
    assert cut == []
    assert 'saveFile.picture.name(title, chosen.suffix, "Mind map")' in (JS / "whiteboard-export.js").read_text(encoding="utf-8")


def test_a_board_picture_is_drawn_before_anything_was_pressed():
    """The kept picture of a board (whiteboard-thumbs.js) is drawn as the board opens, with the frame's file not in yet."""
    text = (JS / "whiteboard-export.js").read_text(encoding="utf-8")
    body = text[text.index("async function wbRasterizeSvg(") :]
    body = body[: body.index("\n  }\n")]
    assert body.index("await wbInlineSvgImages(") < body.index("saveFile.picture")
