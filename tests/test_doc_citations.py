"""Citations: `[@key]` in the prose, `[@key]: the source` at the foot (DOCUMENTS_PLAN row 2).

Read view turns each defined citation into a footnote, so the numbers follow the
order of first use and the list renumbers itself when paragraphs move. The pure
region runs in node; the wiring is read from the source; the drive is in CHANGELOG.
"""

from __future__ import annotations
from tests._app_js import frontend_text, MOVED_OUT

import json
import shutil
import subprocess
from pathlib import Path
from tests._js_scope import unwrapped

import pytest

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "frontend" / "js"

node = pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")


def _read(name: str) -> str:
    return frontend_text(name) if name == "documents.js" or name in MOVED_OUT else (JS / name).read_text(encoding="utf-8")


def _run(expr: str) -> object:
    text = unwrapped(_read("documents-prose.js"))
    region = text[text.index("// DOC-CITE-BEGIN") : text.index("// DOC-CITE-END")]
    script = "function docPairInput() {}\nconst window = {};\n" + _read("cite-engine.js") + "\nconst { CiteEngine } = window;\n" + region + f"\nconsole.log(JSON.stringify({expr}));\n"
    out = subprocess.run(["node", "-"], input=script, capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr[-500:]
    return json.loads(out.stdout.strip().splitlines()[-1])


@node
def test_a_key_comes_from_the_host_or_the_first_words_and_never_repeats() -> None:
    got = _run(
        "[docPairInput.citeKey('https://www.example.com/a?b=1', []),"
        " docPairInput.citeKey('Smith, J. (2020). Notes on tiling', []),"
        " docPairInput.citeKey('https://example.org/x', ['example', 'example2']),"
        " docPairInput.citeKey('!!!', [])]"
    )
    assert got == ["example", "smith-j", "example3", "source"]


@node
def test_defined_citations_become_footnotes_and_undefined_ones_stay() -> None:
    text = "A [@smith] and [@nobody].\\n```\\n[@smith]\\n```\\n\\n[@smith]: Smith, 2020"
    got = _run(f"CiteEngine.written('{text}')")
    assert got == "A [^smith] and [@nobody].\n```\n[@smith]\n```\n\n[^smith]: Smith, 2020"
    assert _run("CiteEngine.written('plain [@a]')") == "plain [@a]"


@node
def test_citing_writes_the_mark_at_the_caret_and_the_source_at_the_foot() -> None:
    got = _run("docPairInput.citeInsert('One two.\\n', 3, 3, 'https://example.com/p')")
    assert got == {"value": "One[@example] two.\n\n[@example]: <https://example.com/p>\n", "caret": 13}
    again = _run(
        "docPairInput.citeInsert('A.\\n\\n[@example]: <https://example.com/p>\\n', 1, 1, 'https://example.com/p')"
    )
    assert again["value"].count("[@example]:") == 1 and again["value"].startswith("A[@example].")
    second = _run("docPairInput.citeInsert('A.\\n\\n[@x]: one\\n', 1, 1, 'Two, 2021')")
    assert second["value"].endswith("[@x]: one\n[@two-2021]: Two, 2021\n")


@node
def test_a_note_cited_by_title_is_written_as_a_wikilink_and_keeps_its_key() -> None:
    #: The name itself comes from the shared picker (tests/test_link_anything_1222.py); a bookmark's link is keyed by its words.
    assert _run("docPairInput.citeKey('[Tiling guide](https://example.com/a)', [])") == "tiling-guide"
    got = _run("docPairInput.citeInsert('One two.\\n', 3, 3, '[[Tiling notes]]')")
    assert got["value"] == "One[@tiling-notes] two.\n\n[@tiling-notes]: [[Tiling notes]]\n"
    again = _run(
        "docPairInput.citeInsert('A.\\n\\n[@tiling-notes]: [[Tiling notes]]\\n', 1, 1, '[[Tiling notes]]')"
    )
    assert again["value"].count("[@tiling-notes]:") == 1


def test_the_cite_row_opens_the_picker_not_a_bare_prompt() -> None:
    docs = _read("documents.js")
    cite = docs[docs.index('action.custom === "cite"') :][:900]
    assert "docCite.form((form) => form.cite(" in cite and "promptDialog" not in cite


def test_the_wiring_is_in_place() -> None:
    docs = _read("documents.js")
    assert 'cite: { custom: "cite" }' in docs
    assert "docPairInput.citeInsert(" in _read("documents-cite-form.js")
    assert "docCite.forPage(String(raw" in docs
    assert "docCite.live(c, d, visible)" in frontend_text("documents-cm.js")
    assert 'id: "cite"' in frontend_text("editor.js")


@node
def test_a_new_source_is_written_where_read_will_list_it() -> None:
    """Edit and Read show the sources in one order (L-documents-9603): by name, and by first citing when they are numbered."""
    page = "A[@zed] B[@abe]\\n\\n[@abe]: Abe, Al (2001). \"One\".\\n[@zed]: Zed, Zo (2002). \"Two\".\\n"
    cite = (
        "((text) => CiteEngine.spliced(text, CiteEngine.styleEdits(text, CiteEngine.styleOf(text).id).map((e) => [e.from, e.to, e.insert])))"
        "(docPairInput.citeInsert('%s', %d, %d, 'Moss, Mo (2003). \"Mid\".', {name: 'moss'}).value)"
    )
    keys = lambda value: [line.split("]")[0][2:] for line in value.split("\n") if line.startswith("[@") and "]: " in line]  # noqa: E731
    styled = "---\\ncitations: apa\\n---\\n\\n" + page
    escaped = lambda text: text.replace("'", "\\'").replace('"', '\\"')  # noqa: E731
    assert keys(_run(cite % (escaped(styled), 24, 24))) == ["abe", "moss", "zed"]
    assert keys(_run(cite % (escaped(page), 0, 0))) == ["moss", "zed", "abe"]


def test_word_hangs_a_styled_list_of_sources() -> None:
    """Source text: the .docx is built by the page's library; measured there, w:left and w:hanging 720 (L-documents-9602)."""
    text = _read("documents-word.js")
    assert 'planned.style !== "numbers"' in text and "indent: { left: 720, hanging: 720 }" in text
