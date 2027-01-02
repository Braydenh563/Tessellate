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

from tessellate.core import citations, docexport
from tests._clock import least_cpu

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
        "given.cases.map((c) => Object.fromEntries(Object.keys(c.styles).map((id) => { const p = C.plan(c.text, id);"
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
    texts = ["---\ncitations: MLA\n---\nx", "---\ntags: [a]\n---\nx", "citations: mla", "---\ncitations: ieee-2\n---\nx", "---\ncitations: apa6\n---\nx"]
    assert _js("given.texts.map((t) => C.styleOf(t).id)", texts=texts) == [citations.style_of(text) for text in texts] == ["mla", "numbers", "numbers", "ieee-2", "apa6"]


@node
def test_every_style_is_named_once_and_with_its_edition() -> None:
    got = _js("C.STYLES.map((s) => [s.id, s.name, s.heading])")
    assert got == [[key, citations.NAMES[key], heading] for key, heading in citations.STYLES.items()]
    assert [name for _, name, _ in got] == ["Numbered notes", "APA 7", "APA 6", "Harvard (Cite Them Right 12)", "MLA 9", "Chicago 18 (author-date)"]


def test_a_style_the_app_does_not_write_leaves_the_file_as_it_was() -> None:
    """Design 3: a download with no page behind it never takes another style's wording."""
    text = f"---\ncitations: nature\n---\nTiles [@smith].\n\n{JOURNAL}\n"
    assert citations.for_export(text) == text


@pytest.mark.parametrize("count", [8, 9])
def test_apa_6_lists_seven_and_cuts_after_six_beyond(count: int) -> None:
    names = "; ".join(f"Name{i}, A." for i in range(1, count + 1))
    entry = citations.plan(f'x [@a]\n\n[@a]: {names} (2000). "T".', "apa6").entries[0][1]
    assert entry.startswith(f"Name1, A., Name2, A., Name3, A., Name4, A., Name5, A., Name6, A., . . . Name{count}, A. (2000).")
    seven = citations.plan(f'x [@a]\n\n[@a]: {"; ".join(f"N{i}, A." for i in range(1, 8))} (2000). "T".', "apa6").entries[0][1]
    assert seven.startswith("N1, A., N2, A., N3, A., N4, A., N5, A., N6, A., & N7, A. (2000).")


def test_apa_orders_sources_in_one_pair_of_brackets_as_the_list_does() -> None:
    text = 'x [@z][@a]\n\n[@z]: Zed, A. (2001). "T".\n[@a]: Abe, B. (2002). "U".'
    assert citations.plan(text, "apa").marks[0][2] == "(Abe, 2002; Zed, 2001)"
    assert citations.plan(text, "mla").marks[0][2] == "(Zed; Abe)"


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
    assert "Tiles [^smith-p5]." in out
    assert "[^smith-p5]: Smith, J., & Lee, K. (2020). On tiling." in out and out.endswith(", p. 5.\n")


SIDE_BY_SIDE = 'A.[@a][@b] C[@c, 47] D[@b][@c, 47][@c].\n\n[@c]: Cole, Cy (2003). "Three".\n[@a]: Abe, Al (2001). "One".\n[@b]: Bo, Bea (2002). "Two".\n'


@node
def test_a_page_stands_in_its_own_note_and_the_notes_in_the_order_cited() -> None:
    """A blind tester, 2026-12-27: "(p. 47)" hung outside the number, and the list kept the order it was typed in."""
    out = citations.for_export(SIDE_BY_SIDE)
    assert out.startswith("A.[^a][^b] C[^c-p47] D[^b][^c-p47][^c].")
    assert [line.split("]")[0][2:] for line in out.splitlines() if line.startswith("[^")] == ["a", "b", "c-p47", "c"]
    assert '[^c-p47]: Cole, C. (2003). *Three*, p. 47.' in out
    assert _js("given.texts.map(C.written)", texts=[SIDE_BY_SIDE]) == [out]


def test_the_plain_words_number_their_notes() -> None:
    out = docexport.to_plain_text(citations.for_export("`[^a]` [^x] " + SIDE_BY_SIDE))
    assert out.startswith("[^a] [^x] A.[1][2] C[3] D[2][3][4].")
    assert "\n[1] Abe, A. (2001). One.\n[2] Bo, B. (2002). Two.\n[3] Cole, C. (2003). Three, p. 47.\n[4] Cole" in out


def _restyled(text: str, style: str) -> str:
    return _js("C.spliced(given.text, C.styleEdits(given.text, given.style).map((e) => [e.from, e.to, e.insert]))", text=text, style=style)


@node
def test_changing_the_style_moves_each_mark_and_orders_the_sources() -> None:
    """A blind tester: after changing to APA the space before the bracket was missing. Both ways, and the source lines with it."""
    body = _restyled(SIDE_BY_SIDE.replace("D[@b][@c, 47][@c].", "D, the end.[@b] e.g.[@a] so"), "apa")
    assert body.startswith("A [@a][@b]. C [@c, 47] D, the end. [@b] e.g. [@a] so\n")
    assert [line[2] for line in body.splitlines() if line.startswith("[@")] == ["a", "b", "c"]
    styled = "---\ncitations: apa\n---\n" + body
    assert _restyled(styled, "apa") == styled
    back = _restyled(styled, "numbers")
    assert "A.[@a][@b] C[@c, 47] D, the end.[@b] e.g.[@a] so\n\n[@a]: " in back and "References" not in back
    assert "## References\n\n1. Kept" in _restyled(styled.replace("## References\n", "## References\n\n1. Kept\n"), "numbers")


@node
def test_words_in_brackets_never_touch_the_word_before() -> None:
    text = "---\ncitations: apa\n---\n" + SIDE_BY_SIDE
    out = citations.for_export(text)
    assert "A. (Abe, 2001; Bo, 2002) C (Cole, 2003, p. 47) D (Bo" in out
    assert _js("given.texts.map(C.written)", texts=[text]) == [out]


@node
@pytest.mark.parametrize(("style", "cited", "listed"), [
    ("apa", "(King, 1963)", "King, M. L., Jr. (1963)."),
    ("mla", "(King)", "King, Martin Luther, Jr."),
    ("chicago", "(King 1963)", "King, Martin Luther, Jr."),
    ("harvard", "(King, 1963)", "King, M.L., Jr. (1963)"),
])
def test_a_junior_is_cited_by_the_family_name_and_listed_with_the_ending_last(style: str, cited: str, listed: str) -> None:
    text = f'---\ncitations: {style}\n---\nNow [@k].\n\n[@k]: King, Martin Luther, Jr. (1963). "Strength to Love". Harper.\n'
    out = citations.for_export(text)
    assert cited in out and listed in out
    assert _js("given.texts.map(C.written)", texts=[text]) == [out]


def test_a_long_run_of_brackets_is_read_in_no_time() -> None:
    text = "[@a]: x\n" + "[@a, " * 40_000 + "(2020). \"" * 20_000
    cpu, _made = least_cpu(lambda: citations.for_export(text), under=2)
    assert cpu.took < 2


@pytest.mark.parametrize("style", ["apa", "apa6"])
def test_apa_gives_a_doi_as_https_doi_org_however_it_was_copied(style):
    text = 'x [@a]\n\n[@a]: Abe, A. (2002). "T". In J, 1, 2-3. <http://dx.doi.org/10.1/X>.'
    assert citations.plan(text, style).entries[0][1].endswith("<https://doi.org/10.1/X>")
    said = _js(f"C.plan(given.text, '{style}').entries[0].text", text=text)
    assert said.endswith("<https://doi.org/10.1/X>")
