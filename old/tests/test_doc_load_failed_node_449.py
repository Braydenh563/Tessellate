"""Source text: the failure node and the callers are read from the page and scripts as text; the measured sweep is in the CHANGELOG line.

A failed documents load has its own node, never the `<p id="doc-empty">` (L-ui-modernisation-449).

Measured with /documents answering 500 at 1440x900: `#doc-empty` (a `p.muted.empty-line`, 232px wide, start-aligned)
took an icon, two paragraphs and a button, 190px tall: block content inside a paragraph, off the `.empty-state`
recipe. The failure now draws in `#doc-load-failed`, an `.empty-state`. The list's own empty line is the
`.empty-line` recipe the sidebar group uses (docs/DESIGN.md, empty line row); the Skills empty state already was an
`.empty-state` (`#skills-empty`: 32px 16px padding, centred).
"""

from __future__ import annotations

import re
from pathlib import Path

JS = Path(__file__).resolve().parents[1] / "frontend" / "js"
INDEX = Path(__file__).resolve().parents[1] / "frontend" / "index.html"


def test_no_caller_writes_a_failure_into_the_documents_empty_line():
    for path in JS.glob("*.js"):
        text = path.read_text(encoding="utf-8")
        assert not re.search(r'surfaceFailed\(\s*(?:document\.getElementById|\$)\(\s*"doc-empty"', text), path.name


def test_the_failure_node_is_an_empty_state_beside_the_empty_line():
    html = INDEX.read_text(encoding="utf-8")
    assert re.search(r'<div id="doc-load-failed" class="empty-state hidden"></div>', html)
    assert re.search(r'<p id="doc-empty" class="muted empty-line hidden">', html)
    assert 'surfaceFailed(failed, "your documents"' in (JS / "documents-surface.js").read_text(encoding="utf-8")


def test_the_skills_empty_state_is_an_empty_state():
    text = (JS / "library-skills-docs.js").read_text(encoding="utf-8")
    assert 'empty.className = "empty-state hidden"' in text
