"""A text's counts and outline from one utilities module (CHAT_PLAN section
2, the documents row): words, characters and lines equal `wc` on the
fixture, the browser's `textCounts` equals the server's `utilities.counts`,
and the editor's outline (`docScanHeadings`) equals `utilities.outline`.
Also "find" with the same windows: a documents search reads "last week" as
the notes search does."""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
from datetime import datetime, timedelta
from pathlib import Path

import pytest

from tessellate.ai import utilities
from tests._app_js import documents_text
from tessellate.core import cjk
from tests._clock import SUITE_NOW, pin_clock


@pytest.fixture(autouse=True)
def _suite_clock(monkeypatch):
    """Data here is built from SUITE_NOW, and the app reads the same pinned clock."""
    pin_clock(monkeypatch, SUITE_NOW)

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "tests/fixtures/utilities/counts_1010.md"
JS = ROOT / "frontend/js"


def _wc() -> dict:
    env = {**os.environ, "LC_ALL": "C.UTF-8"}
    out = subprocess.run(["wc", "-w", "-m", "-l", str(FIXTURE)], capture_output=True, text=True, env=env, check=True)
    lines, words, chars = (int(n) for n in out.stdout.split()[:3])
    return {"lines": lines, "words": words, "chars": chars}


def _function(path: Path, name: str) -> str:
    src = path.read_text(encoding="utf-8")
    start = src.index(f"function {name}(")
    #: A wrapped file (one closure) keeps its functions two spaces in (doc24-1102).
    line = src[src.rfind("\n", 0, start) + 1 : start]
    close = "\n" + line[: len(line) - len(line.lstrip(" "))] + "}\n"
    end = src.index(close, start) + len(close)
    return src[start:end]


def _node(script: str):
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=60, check=True)
    return json.loads(out.stdout)


@pytest.mark.skipif(shutil.which("wc") is None, reason="wc is not installed")
def test_the_counts_equal_wc_on_the_fixture():
    got = utilities.counts(FIXTURE.read_text(encoding="utf-8"))
    assert {k: got[k] for k in ("words", "chars", "lines")} == _wc()
    assert got["read"] == "under a min"


@pytest.mark.skipif(shutil.which("node") is None or shutil.which("wc") is None, reason="node or wc missing")
def test_the_browser_counts_the_same():
    text = FIXTURE.read_text(encoding="utf-8")
    source = (JS / "settings-wiring.js").read_text(encoding="utf-8")
    shared = source[source.index("const WORD_PER_CHARACTER") : source.index("function textCounts(")]
    fn = "const TEXT_READING_WPM = 220;\n" + shared + _function(JS / "settings-wiring.js", "textCounts")
    got = _node(fn + f"\nconsole.log(JSON.stringify(textCounts({json.dumps(text)})));")
    assert {k: got[k] for k in ("words", "chars", "lines")} == _wc()
    assert got["read"] == utilities.counts(text)["read"]


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
@pytest.mark.parametrize("text", ["", "two words", "考え：仕事を済ませてから、練習", "buy 牛乳 and 卵", "한국어 단어", "  spaced   out  "])
def test_the_browser_and_the_server_count_words_the_same_way(text):
    source = (JS / "settings-wiring.js").read_text(encoding="utf-8")
    shared = source[source.index("const WORD_PER_CHARACTER") : source.index("function textCounts(")]
    got = _node(shared + f"\nconsole.log(JSON.stringify(wordCount({json.dumps(text)})));")
    assert got == cjk.word_count(text)


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
def test_the_editor_outline_is_the_servers():
    text = FIXTURE.read_text(encoding="utf-8")
    fn = _function(JS / "documents-outline.js", "docScanHeadings")
    got = _node(fn + f"\nconsole.log(JSON.stringify(docScanHeadings({json.dumps(text)})));")
    assert got == utilities.outline(text, max_level=4)
    assert [h["text"] for h in got] == ["Harbor plan", "Costs", "Notes for Sam", "Second part", "Open questions"]


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
@pytest.mark.parametrize(
    ("text", "heads"),
    [
        ("---\nstatus: draft\ntags: [a, b]\n---\n\n# Plan\n\nSub\n---\n", [("Plan", 5), ("Sub", 7)]),
        ("---\n# a comment\ndue: 2026-12-30\n---\nTitle\n===\n", [("Title", 4)]),
        ("---\nstatus: draft\n---", []),
        ("---\nnever closed\n\n# Plan\n", [("Plan", 3)]),
    ],
)
def test_the_properties_block_is_not_a_heading(text, heads):
    """Its closing `---` read as the underline of its last line: the outline opened with "tags: [a, b]"."""
    fn = _function(JS / "documents-outline.js", "docScanHeadings")
    got = _node(fn + f"\nconsole.log(JSON.stringify(docScanHeadings({json.dumps(text)})));")
    assert [(h["text"], h["line"]) for h in got] == heads
    assert got == utilities.outline(text, max_level=4)


def test_reading_time_wording():
    assert [utilities.reading_time(n) for n in (0, 100, 440, 220 * 90)] == ["", "under a min", "2 min read", "1.5h read"]


def test_no_count_of_its_own_in_the_documents_bundle():
    docs = documents_text()
    assert "READING_WPM" not in re.sub(r"//.*", "", docs)
    assert docs.count("textCounts(") >= 3


def test_a_window_in_the_documents_search_is_a_window(client, session):
    from tessellate.core.database import Document

    token = client.post("/auth/setup", json={"password": "first-pass"}).json()["token"]
    headers = {"X-Auth-Token": token}
    now = SUITE_NOW.replace(tzinfo=None)
    #: Q24 (the owner): "last week" is the previous Monday to Sunday, so the two recent documents sit inside that week
    #: whatever day the suite runs on.
    last_monday = datetime.combine((now - timedelta(days=now.weekday() + 7)).date(), datetime.min.time()).replace(hour=12)
    session.add_all([
        Document(title="Harbor roof", content="the harbor roof", updated_at=last_monday + timedelta(days=1)),
        Document(title="Harbor crane", content="the harbor crane", updated_at=now - timedelta(days=60)),
        Document(title="Garden", content="beds", updated_at=last_monday + timedelta(days=2)),
    ])
    session.commit()
    titles = lambda q: sorted(d["title"] for d in client.get("/documents", params={"q": q}, headers=headers).json())  # noqa: E731
    assert titles("harbor") == ["Harbor crane", "Harbor roof"]
    assert titles("harbor in the last week") == ["Harbor roof"]
    assert titles("last week") == ["Garden", "Harbor roof"]


def test_the_document_status_bar_shows_lines_not_only_counts_them():
    """OPEN ledger 299: `textCounts` returned `lines` and nothing showed it.
    The bar now reads characters, words, lines and the reading time."""
    from pathlib import Path

    root = Path(__file__).resolve().parents[1] / "frontend"
    source = documents_text()
    block = source[source.index("function renderDocCounts") : source.index("function renderDocStatusBar")]
    assert "docLineCount(" in block
    assert "line${" in block or "line\"" in block
    assert "lines" in (root / "index.html").read_text(encoding="utf-8").split('id="doc-counts"')[1][:200]
    helper = source[source.index("function docLineCount") :][:400]
    assert 'endsWith("\\n")' in helper


def test_the_palette_has_a_help_button_that_takes_its_own_escape():
    """OPEN ledger 289: the timer, stopwatch and Count words are palette rows
    with no surface of their own, so the palette's foot carries a `?`
    (`data-help-for`). The first Escape closes that help only; the palette
    closes on the next (menus.js marks the press as spent)."""
    from pathlib import Path

    root = Path(__file__).resolve().parents[1] / "frontend"
    html = (root / "index.html").read_text(encoding="utf-8")
    card = html[html.index('id="palette-card"') : html.index('id="history-overlay"')]
    assert 'data-help-for="palette-help"' in card and 'aria-controls="palette-help"' in card
    assert 'id="palette-help"' in card
    assert "<b>Timer</b>" in card
    from tests._guide import guide

    assert "a stopwatch and Count words" in guide("command-palette")
    wiring = (root / "js" / "settings-wiring.js").read_text(encoding="utf-8")
    assert "if (!e.helpPopoverSpent) closePalette();" in wiring
