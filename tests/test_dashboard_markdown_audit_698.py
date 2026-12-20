"""Source text: an audit of which files call `renderMarkdown`, which only the source can say.

L-general-698, the audit: which dashboard surfaces render markdown. Exactly two do (the week digest card and the
focus note, both through `renderMarkdown`); every other dashboard widget shows stripped plain text (notes via
`stripFrontmatter` and `[[...]]` unwrapping, BL-22-9). A third caller must be added here on purpose."""

import re
from pathlib import Path

JS = Path(__file__).resolve().parent.parent / "frontend" / "js"
RENDERERS = {
    "dashboard-cards.js": 2,
    "dashboard-focus.js": 1,
}


def test_only_the_digest_and_the_focus_note_render_markdown_on_the_dashboard():
    found = {}
    for path in sorted(JS.glob("dash*.js")):
        n = len(re.findall(r"(?<![\w.])renderMarkdown\(", path.read_text(encoding="utf-8")))
        if n:
            found[path.name] = n
    assert found == RENDERERS, found
