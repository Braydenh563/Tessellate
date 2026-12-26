"""Source text: that no other module spells the box of a task line cannot be seen by running one (L-general-3731).

One shape of a task line: every reader of `- [ ]` answers as the shared fixture says.

About sixty regexes each had their own shape, so a numbered task was a task to the Tasks list and not to the chat.
"""

from __future__ import annotations

import importlib
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
CASES = json.loads((Path(__file__).parent / "fixtures" / "task_lines.json").read_text(encoding="utf-8"))["cases"]

#: (module, the pattern's name, which lines it is for): "any" box, "open", "done"; "named" variants need words.
READERS = [
    ("core.note_marks", "TASK_LINE", "any"),
    ("ai.line_kind", "OPEN_TASK_LINE", "open"),
    ("ai.study", "BOX", "any"),
    ("ai.study", "_CHECK", "any-named"),
    ("ai.ask_shape", "_TASK", "any-named"),
    ("ai.activity", "_CHECK_ITEM", "any-named"),
    ("ai.composer_items", "_CHECK", "any-named"),
    ("ai.composer_mermaid", "_TASK", "any-named"),
    ("ai.composer_mermaid_more", "_BOX", "any-named"),
    ("ai.notebook_filters", "_BOX", "any"),
    ("ai.follow_items", "_BOX_LINE", "any-named"),
    ("ai.parity_acts", "_OPEN_ITEM", "open-named"),
    ("ai.slash_more", "_OPEN_BOX", "open-named"),
    ("ai.composer_slots", "_OPEN_BOX", "open-named"),
    ("ai.task_acts", "_BOX", "open-named"),
    ("ai.task_acts", "_TICKED", "done-named"),
    ("ai.composer_plan", "_DONE", "done"),
    ("entry.task_lines", "_BOX", "any"),
    ("api.routes_entities", "_TASK", "any"),
    ("api.chat_cited", "_CHECKLIST", "any"),
    ("api.entry_out", "_TASK_DONE", "done"),
]


@pytest.mark.parametrize(("module", "name", "kind"), READERS, ids=[f"{m}.{n}" for m, n, _ in READERS])
def test_every_reader_answers_as_the_fixture_does(module: str, name: str, kind: str) -> None:
    pattern = getattr(importlib.import_module(f"tessellate.{module}"), name)
    state, _, named = kind.partition("-")
    wrong = []
    for case in CASES:
        mark = case["mark"]
        wanted = mark is not None and (state == "any" or (mark == " ") == (state == "open")) and (not named or bool(case["words"]))
        if bool(pattern.search(case["line"])) is not wanted:
            wrong.append(f"{case['line']!r}: {'missed' if wanted else 'read as a task'}")
    assert not wrong, "; ".join(wrong)


def test_the_one_reader_takes_a_line_apart() -> None:
    from tessellate.core import task_line

    for case in CASES:
        found = task_line.read(case["line"])
        assert (found[2], found[3]) == (case["mark"], case["words"]) if case["mark"] else found is None, case["line"]


def test_the_page_reads_the_same_lines() -> None:
    """The page's `mdList.task`, run by node on the same fixture."""
    markdown = (ROOT / "frontend" / "js" / "markdown.js").read_text(encoding="utf-8")
    block = markdown.split("// MD-LISTS-BEGIN")[1].split("// MD-LISTS-END")[0]
    script = f"{block}\nconst cases = {json.dumps(CASES)};\nconsole.log(JSON.stringify(cases.map((c) => mdList.task(c.line)?.slice(1) ?? null)));"
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    said = json.loads(subprocess.run([node, "-e", script], capture_output=True, text=True, check=True, timeout=60).stdout)
    for case, got in zip(CASES, said, strict=True):
        assert got == ([case["mark"], case["words"]] if case["mark"] else None), case["line"]


def test_no_new_shape_of_a_task_line_is_written_elsewhere() -> None:
    """A box is read through core/task_line.py; a pattern that only strips one off may still spell it."""
    reads = re.compile(r"(?:\[-\*\+\]|\[-\*\]|-\s?)(?:\\s[*+?]?|\[ \\t\][*+]?| \??)\\\[(?:\(\??P?<?\w*>?)?(?:\[ xX?\]|\\s|\[xX\]| \\\])")
    #: The one reader, and two that only take a box off a line they have already chosen to read.
    allowed = {"task_line.py", "kept_numbers.py", "composer_notes.py"}
    src = ROOT / "src" / "tessellate"
    found = [f"{p.name}:{n}" for p in src.rglob("*.py") if p.name not in allowed
             for n, line in enumerate(p.read_text(encoding="utf-8").split("\n"), 1) if re.search(r"^_?[A-Z_]+ *=", line) and reads.search(line)]
    assert not found, found
