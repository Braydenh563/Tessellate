"""Source text: a missing script's wording is read, since no browser run can lose a file; the rest is run in the app.

Row L-documents-10001: citations, captions, references, contents, lists and the index are real fields in a Word file,
and are the document's own lines again when it comes back, from here or from Word."""

from __future__ import annotations

import base64
import io
import json
import re
import shutil
import subprocess
import xml.dom.minidom
import zipfile
from pathlib import Path

import pytest

from tests import _word_docx
from tests._live_server import run_node

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "frontend" / "js"

ESSAY = """---
citations: apa
notes: end
style-heading-1: "serif, 20pt, #1f3a5f, bold, center"
style-quote: "15pt, #2a6b2a"
style-caption: 11pt
tags:
  - sleep
---

# Sleep and memory

[TOC]

[List of figures]

[List of tables]

## Why we sleep ^why

People sleep for a third of their lives [@walker-2017, p. 12]. Later work agrees [@smith-2020][@who-2019, ch. 3], and [-@smith-2020] says so *plainly*.[^1] See [[#^fig-owls]] and [[#^tab-costs]], or [[#^fig-owls|the owls]], in [[#^why]]. Owls%%index: birds, owls%% and naps%%index: naps%% matter.

Figure: Owls at *night* ^fig-owls

Table: What it costs ^tab-costs

| A | B |
| --- | --- |
| 1 | 2 |

### Steps

1. First
  a. Lay it out
  b. Weigh it
    i. Once
    ii. Twice
2. Second ^step-two
  a. Again from a

Counted on:

4. Fourth
5. Fifth

Or so:

1) One
2) Two

As in step [[#^step-two]]. `[[#^why]]` stays code.

[Bibliography: walker-2017]

## References

[@walker-2017]: Walker, Matthew (2017). "Why We Sleep". Scribner.
[@smith-2020]: Smith, Jane; Jones, Bob (2020-03-05). "Sleep and memory". In Sleep, 12(3), 44-59. <https://doi.org/10.1000/xyz>.
[@who-2019]: World Health Organization (n.d.). "Sleep facts". WHO. <https://who.int/sleep>. Accessed 2026-12-01. Kept as WHO page.
[@typed]: Somebody, a talk at the owl club

## Index

[Index]

[^1]: A note with a [link](https://example.com/a) in it.
"""


@pytest.fixture(scope="module")
def trip(tmp_path_factory: pytest.TempPathFactory) -> dict:
    data = tmp_path_factory.mktemp("word-fields")
    essay = data / "essay.md"
    essay.write_text(ESSAY, encoding="utf-8")
    word = _word_docx.write(data / "word.docx")
    tracked = _word_docx.write(data / "tracked.docx", tracked=True)
    return run_node(data, "_word_fields_live.js", ESSAY=str(essay), WORD=str(word), TRACKED=str(tracked), CSL=str(ROOT / "tests" / "fixtures" / "csl"))


def _halves(text: str) -> tuple[set[str], str]:
    """A document as its properties, in any order, and its words."""
    _, front, body = text.split("---\n", 2)
    return set(front.splitlines()), body.strip()


def test_a_document_comes_back_from_word_as_it_left(trip: dict) -> None:
    assert trip["errors"] == []
    assert _halves(trip["back"]["apa"]) == _halves(ESSAY)


def test_numbered_notes_come_back_as_citations(trip: dict) -> None:
    assert _halves(trip["back"]["numbers"]) == _halves(ESSAY.replace("citations: apa\n", ""))


def test_an_added_style_comes_back_too_its_notes_as_citations(trip: dict) -> None:
    for name in ("ieee", "footnote"):
        assert _halves(trip["back"][name]) == _halves(ESSAY.replace("citations: apa", f"citations: {trip[name]}")), name
    #: Each citation is a field in its note; the numbered style's stands in the text.
    assert "CITATION walker-2017 \\p 12" in _instructions(trip, "footnote", "word/endnotes.xml")
    assert 'CITATION smith-2020 \\m who-2019 \\s ", ch. 3"' in _instructions(trip, "ieee")


def _instructions(trip: dict, style: str, part: str = "word/document.xml") -> list[str]:
    archive = zipfile.ZipFile(io.BytesIO(base64.b64decode(trip["files"][style])))
    xml = archive.read(part).decode("utf-8")
    return [found.strip().replace("&quot;", '"') for found in re.findall(r"<w:instrText[^>]*>([^<]*)<", xml)]


def test_word_finds_its_own_fields_in_the_file(trip: dict) -> None:
    said = _instructions(trip, "apa")
    for wanted in (
        "CITATION walker-2017 \\p 12", 'CITATION smith-2020 \\m who-2019 \\s ", ch. 3"', "CITATION smith-2020 \\n", "BIBLIOGRAPHY",
        "BIBLIOGRAPHY \\m walker-2017", "SEQ Figure \\* ARABIC", "SEQ Table \\* ARABIC", "REF _Ref_fig_owls \\h", "REF _Ref_step_two \\r \\h",
        'TOC \\h \\z \\c "Figure"', 'TOC \\h \\z \\c "Table"', 'XE "birds:owls"', 'INDEX \\h "A" \\c "1"',
    ):
        assert wanted in said, (wanted, said)
    #: `notes: end` is endnotes in Word, and a numbered citation is one of them.
    assert "CITATION walker-2017 \\p 12" in _instructions(trip, "numbers", "word/endnotes.xml")


def test_the_file_looks_like_an_essay_where_nothing_updates_its_fields(trip: dict) -> None:
    """Two testers' LibreOffice pages: sources flush left beside a contents list, dots leading to no number, no room anywhere."""
    archive = zipfile.ZipFile(io.BytesIO(base64.b64decode(trip["files"]["apa"])))
    body = archive.read("word/document.xml").decode("utf-8")
    assert body.count('w:hanging="720"') >= 3 and 'w:val="TOCHeading"' in body
    assert not re.search(r"<w:tab/><w:t[^>]*></w:t>", body)
    looks = archive.read("word/styles.xml").decode("utf-8")
    assert 'w:after="160"' in looks and "Calibri" in looks and '<w:color w:val="2E74B5"/>' in looks
    #: A line height with no rule was read as a fixed 13 points, so a title of two lines stood on itself.
    lines = re.findall(r'<w:spacing [^>]*w:line=[^>]*>', looks + body)
    assert lines and all('w:lineRule="auto"' in one for one in lines)


def test_every_field_opened_is_closed_and_every_part_is_xml(trip: dict) -> None:
    for data in trip["files"].values():
        archive = zipfile.ZipFile(io.BytesIO(base64.b64decode(data)))
        for name in archive.namelist():
            if name.endswith((".xml", ".rels")):
                xml.dom.minidom.parseString(archive.read(name))
        body = archive.read("word/document.xml").decode("utf-8")
        assert body.count('fldCharType="begin"') == body.count('fldCharType="end"') > 10
        assert len(re.findall("<w:bookmarkStart ", body)) == len(re.findall("<w:bookmarkEnd ", body)) > 4
        assert not re.search("[\ue000-\uf8ff]", body)
        assert body.count('<w:pStyle w:val="Caption"/>') == 2
        assert "customXml/item1.xml" in archive.read("word/_rels/document.xml.rels").decode("utf-8")
        assert "itemProps1.xml" in archive.read("[Content_Types].xml").decode("utf-8")
        #: The properties are the document's own, never words on its page.
        assert "tags:" not in body and "tags:" in archive.read("docProps/custom.xml").decode("utf-8")


def test_a_file_word_wrote_is_read_as_this_apps_lines(trip: dict) -> None:
    assert trip["back"]["word"] == f'---\nstyle-heading-1: "20pt, #8a3b12"\ncitations: mla\n---\n\n{_word_docx.LINES}'


def test_tracked_changes_keep_the_fields_too(trip: dict) -> None:
    said = trip["back"]["tracked"]
    assert "citations: mla" in said and 'style-heading-1: "20pt, #8a3b12"' in said and "{++ Added.++}" in said
    for line in ("[TOC]", "Figure: A tawny owl ^fig-a-tawny-owl", "hunt at night [@Smi20, pp. 12-14]", "[[#^tab-hours-slept]]"):
        assert line in said, line


def _node(script: str, *args: str) -> object:
    if not shutil.which("node"):
        pytest.skip("needs node")
    files = [JS / name for name in ("cite-engine.js", "documents-word-fields.js", "documents-styles.js", "documents-word-read.js")]
    loaded = "global.window = global;" + "".join(f"(0, eval)(require('fs').readFileSync({json.dumps(str(one))}, 'utf8'));" for one in files)
    page = (JS / "markdown.js").read_text(encoding="utf-8")
    loaded += page[page.index("// MD-LISTS-BEGIN") : page.index("// MD-LISTS-END")]
    done = subprocess.run(["node", "-e", loaded + script, *args], capture_output=True, text=True, timeout=60, check=False)
    assert done.returncode == 0, done.stderr[-1500:]
    return json.loads(done.stdout)


def test_the_file_is_a_sound_zip_again(tmp_path: Path) -> None:
    source = _word_docx.write(tmp_path / "w.docx")
    out = tmp_path / "out.docx"
    said = _node(
        "(async () => { const fs = require('fs'); const [from, to] = process.argv.slice(-2);"
        "const got = await docWordRead(new File([fs.readFileSync(from)], 'w.docx'));"
        "fs.writeFileSync(to, Buffer.from(await got.file.arrayBuffer()));"
        "const junk = await docWordRead(new File(['no zip at all, only words'], 'j.docx')).catch(() => 'threw');"
        "process.stdout.write(JSON.stringify([got.tracked, got.props, junk])); })();",
        str(source), str(out),
    )
    assert said[:2] == [False, [["style-heading-1", '"20pt, #8a3b12"'], ["citations", "mla"]]] and said[2] is None
    with zipfile.ZipFile(out) as made, zipfile.ZipFile(source) as first:
        assert made.testzip() is None and made.namelist() == first.namelist()
        assert made.read("word/styles.xml") == first.read("word/styles.xml")


def test_code_and_a_name_nobody_has_are_left_alone() -> None:
    said = _node(
        "const got = docWordFields.prepare('A `[[#^x]]` and [[#^nobody]]\\n\\n```\\nFigure: no\\n[Index]\\n```\\n\\nFigure: yes');"
        "process.stdout.write(JSON.stringify([got.text, got.events.length]));"
    )
    assert "A `[[#^x]]` and [[#^nobody]]" in said[0] and "```\nFigure: no\n[Index]\n```" in said[0]
    assert said[1] == 3
