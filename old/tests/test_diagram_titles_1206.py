"""Source text: the namer is a page function run in node from its text, and one check reads that every place a diagram is made calls it.

A new diagram's name says what it is (L-documents-123).

The owner, 2026-12-06: a date answer named "Diagram 2026-11-11 07:10 l0xb",
a UTC stamp and four random letters, and the owner did not know it ("did I
delete it??"). A new diagram is named by its kind and first label
("Flowchart: Start"), or its kind and the local time when nothing is
labelled, and kept unique with " (2)". One helper names it at all four
places a diagram document is made; documents that exist keep their titles.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "frontend" / "js"
MERMAID = (JS / "documents-mermaid.js").read_text(encoding="utf-8")
EMBED = (JS / "diagram-embed.js").read_text(encoding="utf-8")
REGION = MERMAID[MERMAID.index("// DIAGRAM-MODEL-BEGIN") : MERMAID.index("// DIAGRAM-MODEL-END")]


def _run(expr: str):
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    #: A file, not `node -e`: the conftest's installer guard refuses some argv. The local clock is pinned by TZ.
    with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as handle:
        handle.write(REGION + f"\nprocess.stdout.write(JSON.stringify({expr}));")
    try:
        out = subprocess.run([node, handle.name], capture_output=True, text=True, timeout=60, check=True, env={"TZ": "Australia/Brisbane"})
    finally:
        Path(handle.name).unlink(missing_ok=True)
    return json.loads(out.stdout)


#: 11 November 2026, 07:10 in Brisbane; 21:10 the day before in UTC.
WHEN = "new Date(Date.UTC(2026, 10, 10, 21, 10))"


@pytest.mark.parametrize(("source", "name"), [
    ("flowchart TD\n  A[Start] --> B{Ready?}\n  B -->|yes| C[Ship it]", "Flowchart: Start"),
    ("graph LR\n  login[Log in] --> home", "Flowchart: Log in"),
    ("mindmap\n  root((Exam revision))\n    Week 1", "Mind map: Exam revision"),
    ("timeline\n  title Semester two\n  Week 1 : lectures", "Timeline: Semester two"),
    ("sequenceDiagram\n  participant A as Alice\n  A->>B: hi", "Sequence: Alice"),
    ("pie\n  title Where the week went\n  \"Uni\" : 40", "Pie chart: Where the week went"),
    ("erDiagram\n  CUSTOMER ||--o{ ORDER : places", "Entity diagram: CUSTOMER"),
    ("---\ntitle: Week plan\n---\nflowchart TD\n  A[Start]", "Flowchart: Week plan"),
    ("flowchart TD\n  %% a comment\n  A[\"**Start** here\"]", "Flowchart: Start here"),
])
def test_a_diagram_is_named_by_its_kind_and_first_label(source, name):
    assert _run(f"diagramModel.title({json.dumps(source)}, {WHEN})") == name


@pytest.mark.parametrize(("source", "name"), [
    ("flowchart TD", "Flowchart 11 Nov 2026 07:10"),
    ("", "Diagram 11 Nov 2026 07:10"),
    ("sequenceDiagram", "Sequence 11 Nov 2026 07:10"),
])
def test_an_unlabelled_diagram_is_named_in_local_time(source, name):
    assert _run(f"diagramModel.title({json.dumps(source)}, {WHEN})") == name


def test_a_long_label_is_cut_at_a_word_and_has_no_link_syntax():
    got = _run("diagramModel.title('flowchart TD\\n  A[Plan the whole | semester #2 of [study] and every one of the assessments]', " + WHEN + ")")
    assert got.startswith("Flowchart: Plan the whole semester 2 of study") and len(got) <= 60 and not re.search(r"[\[\]|#]", got), got


def test_a_taken_name_gets_a_number_in_brackets():
    taken = "new Set(['flowchart: start', 'flowchart: start (2)'])"
    assert _run(f"diagramModel.fresh('Flowchart: Start', {taken})") == "Flowchart: Start (3)"
    assert _run(f"diagramModel.fresh('Plan', {taken})") == "Plan"


def test_every_place_a_diagram_is_made_uses_the_one_helper():
    both = MERMAID + EMBED
    assert "toISOString().slice(0, 16)" not in both and "Math.random().toString(36)" not in both
    assert EMBED.count("diagramModel.name(") == 2 and MERMAID.count("diagramModel.name(next)") == 2, (EMBED.count("diagramModel.name("), MERMAID.count("diagramModel.name(next)"))
    assert "documentName" not in EMBED and "const freshTitle" not in EMBED
