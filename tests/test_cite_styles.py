"""Source text: the drawing engine is run in node, whole, beside its Python twin. One citation, two engines: cite-engine.js draws it, core/citations.py exports it.

`tests/fixtures/citations.json` holds the wording of every style, and both must
write exactly it, so a file that leaves the app says what the page said.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from tessellate.core import citations

ROOT = Path(__file__).resolve().parents[1]
CASES = json.loads((ROOT / "tests" / "fixtures" / "citations.json").read_text(encoding="utf-8"))
STYLES = [(case["name"], style) for case in CASES for style in case["styles"]]

node = pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")

JOURNAL = '[@smith]: Smith, Jane; Lee, Kim (2020). "On tiling". In Nature, 12(3), 4-9. <https://doi.org/10.1/x>.'
PAGE = '[@who]: World Health Organization (2021-03-04). "Sleep". WHO. <https://www.who.int/a>. Accessed 2026-12-26. Kept as [[Sleep]].'


def _case(name: str) -> dict:
    return next(case for case in CASES if case["name"] == name)


def _js(expr: str, **given: object) -> object:
    script = (
        "global.window = {};\n"
        + (ROOT / "frontend" / "js" / "cite-engine.js").read_text(encoding="utf-8")
        + f"\nconst given = {json.dumps(given)}; const C = window.CiteEngine;\nconsole.log(JSON.stringify({expr}));\n"
    )
    out = subprocess.run(["node", "-"], input=script, capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr[-500:]
    return json.loads(out.stdout.strip().splitlines()[-1])


@pytest.mark.parametrize(("name", "style"), STYLES)
def test_the_file_that_leaves_says_what_the_page_says(name: str, style: str) -> None:
    case = _case(name)
    planned = citations.plan(case["text"], style)
    assert planned is not None
    assert {"marks": [mark[2] for mark in planned.marks], "entries": [entry[1] for entry in planned.entries]} == case["styles"][style]


@node
def test_the_page_writes_the_wording_on_file() -> None:
    got = _js(
        "given.cases.map((c) => Object.fromEntries(C.STYLES.map(({id}) => { const p = C.plan(c.text, id);"
        " return [id, {marks: p.marks.map((m) => m.words), entries: p.entries.map((e) => e.text)}]; })))",
        cases=CASES,
    )
    assert got == [case["styles"] for case in CASES]


@node
def test_a_source_line_reads_back_as_what_was_written() -> None:
    lines = [JOURNAL.split(": ", 1)[1], PAGE.split(": ", 1)[1], '(n.d.). "Untitled thing".']
    assert _js("given.lines.map((l) => C.write(C.parse(l)))", lines=lines) == lines


@node
def test_both_find_the_style_the_document_names() -> None:
    texts = ["---\ncitations: MLA\n---\nx", "---\ntags: [a]\n---\nx", "citations: mla", "---\ncitations: nonsense\n---\nx"]
    assert _js("given.texts.map((t) => C.styleOf(t).id)", texts=texts) == [citations.style_of(text) for text in texts] == ["mla", "numbers", "numbers", "numbers"]


def test_an_exported_document_carries_a_list_where_its_heading_stands() -> None:
    text = f"---\ncitations: apa\n---\nTiles [@smith, p. 5].\n\n## References\n\n1. an old list\n\n## After\n\nEnd.\n\n{JOURNAL}\n"
    out = citations.for_export(text)
    assert "Tiles (Smith & Lee, 2020, p. 5)." in out
    assert out.index("## References") < out.index("Smith, J., & Lee, K. (2020). On tiling.") < out.index("## After")
    assert "an old list" not in out and "[@" not in out


@node
def test_word_and_the_other_files_carry_the_same_text() -> None:
    texts = [
        head + case["text"] + tail
        for case in CASES
        for head in ("", *(f"---\ncitations: {style}\n---\n" for style in citations.STYLES), "---\ntitle: T\ncitations: apa\n---\n\n")
        for tail in ("", "\n\n## Works cited\n\n1. old\n\n## After\n\nEnd.\n")
    ]
    assert _js("given.texts.map(C.written)", texts=texts) == [citations.for_export(text) for text in texts]


def test_a_line_typed_without_the_marks_of_a_kept_one_still_reads_right() -> None:
    """A blind tester's own lines: a journal with no "In", and an address with no brackets that took in the full stop."""
    text = '---\ncitations: apa\n---\nx [@a][@b]\n\n[@a]: Lee, Kim (2019). "Naps". Sleep, 4, 16.\n[@b]: CDC (2024). "Sleep". CDC. https://cdc.gov/a.html.\n'
    out = citations.for_export(text)
    assert "Naps. *Sleep*, *4*, 16." in out and "<https://cdc.gov/a.html>" in out
    assert _js("given.texts.map(C.written)", texts=[text]) == [out]


def test_the_file_does_not_print_the_name_of_the_style() -> None:
    source = '[@who]: World Health Organization (2021). "Sleep".'
    assert citations.for_export(f"---\ntitle: T\ncitations: apa\n---\n\nx [@who]\n\n{source}\n").startswith("---\ntitle: T\n---\n\nx (")
    assert citations.for_export(f"---\ncitations: apa\n---\n\nx [@who]\n\n{source}\n").startswith("x (World")


def test_without_a_heading_the_list_goes_last_under_the_styles_own() -> None:
    out = citations.for_export(f"---\ncitations: mla\n---\nSleep [@who].\n\n{PAGE}\n")
    assert out.rstrip().endswith('## Works cited\n\nWorld Health Organization. "Sleep." *WHO*, 4 Mar. 2021, [who.int/a](https://www.who.int/a).')


def test_a_document_with_no_style_keeps_its_numbered_notes() -> None:
    out = citations.for_export(f"Tiles [@smith, 5].\n\n{JOURNAL}\n")
    assert "Tiles [^smith] (p. 5)." in out
    assert "[^smith]: Smith, J., & Lee, K. (2020). On tiling." in out


def test_a_long_run_of_brackets_is_read_in_no_time() -> None:
    from tests._clock import least_cpu

    text = "[@a]: x\n" + "[@a, " * 40_000 + "(2020). \"" * 20_000
    cpu, _ = least_cpu(lambda: citations.for_export(text), under=2)
    assert cpu.took < 2, cpu.why
