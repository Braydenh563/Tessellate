"""Source text: the engine is run in node, whole, beside its Python twin. Captions, cross-references, index marks and lists.

`tests/fixtures/references.json` holds what each text reads, and both `documents-refs.js` and `core/docrefs.py` must write exactly it.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from tessellate.core import docexport, docrefs

ROOT = Path(__file__).resolve().parents[1]
CASES = json.loads((ROOT / "tests" / "fixtures" / "references.json").read_text(encoding="utf-8"))
node = pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")


def _js(expr: str, **given: object) -> object:
    sources = "".join((ROOT / "frontend" / "js" / name).read_text(encoding="utf-8") for name in ("cite-engine.js", "documents-refs.js"))
    script = (
        "global.window = {};\n"
        + sources
        + f"\nconst given = {json.dumps(given)}; const R = window.RefsEngine; const C = window.CiteEngine;\nconsole.log(JSON.stringify({expr}));\n"
    )
    out = subprocess.run(["node", "-"], input=script, capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr[-800:]
    return json.loads(out.stdout.strip().splitlines()[-1])


#: A bibliography's entries, as the page asks the citation plan for them.
BIBLIOGRAPHY = """(text) => (keys) => { const lines = text.split("\\n").filter((l) => keys.some((k) => l.startsWith(`[@${k}]:`)));
  const p = C.plan(lines.join("\\n"), C.styleOf(text).id); return p ? p.entries.map((e) => e.text) : []; }"""


@pytest.mark.parametrize("case", CASES, ids=[case["name"] for case in CASES])
def test_a_file_says_what_the_page_says(case: dict) -> None:
    assert docrefs.written(case["text"]) == case["out"]


@node
def test_the_page_writes_the_same_words() -> None:
    got = _js(f"given.cases.map((c) => R.written(c.text, ({BIBLIOGRAPHY})(c.text)))", cases=CASES)
    assert got == [case["out"] for case in CASES]


@node
def test_the_page_reads_each_id_as_on_file() -> None:
    got = _js("given.cases.map((c) => Object.fromEntries([...R.scan(c.text).ids].map(([id, one]) => [id, one.reads])))", cases=CASES)
    assert got == [case["reads"] for case in CASES]


@node
def test_the_index_is_in_letter_groups_with_places_by_heading() -> None:
    got = _js("R.indexOf(R.scan(given.text))", text="## Night\nx %%index: owls%% y %%index: Ants%%\n## Day\nz %%index: owls%% w %%index: birds, emu%%")
    assert [group["letter"] for group in got] == ["A", "B", "O"]
    assert [place["name"] for place in got[2]["entries"][0]["places"]] == ["Night", "Day"]
    assert got[1]["entries"][0]["subs"][0]["term"] == "emu"


def test_a_download_carries_the_words_and_no_marks() -> None:
    text = "An owl %%index: owls%% here.\n\nFigure: Barn ^b\n\nSee [[#^b]]. ==wall== %%old%%"
    said = docexport.markdown_download(text, "Notes")
    assert "Figure 1: Barn" in said and "See Figure 1." in said
    assert "index" not in said and "[^c1]: old" in said
    assert "index" not in docexport.without_comments(text)
    assert [c.body for c in docexport.parse_comments(text)] == ["old"]


@node
def test_an_index_mark_is_no_remark_on_the_page() -> None:
    from tests.test_doc_comments import comment_source

    driver = "const t = %s; console.log(JSON.stringify([docCommentsParse(t).map((c) => c.body), docCommentStrip(t), docCommentFootnotes(t)]));"
    text = "An owl %%index: owls%% here. %%old%%"
    out = subprocess.run(["node", "-e", comment_source() + driver % json.dumps(text)], capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr[-800:]
    bodies, stripped, noted = json.loads(out.stdout)
    assert bodies == ["old"]
    assert "index" not in stripped and "old" not in stripped
    assert noted.count("[^c") == 2 and "%%index: owls%%" in noted
