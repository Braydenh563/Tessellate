"""Source text: an audit of which files call `renderMarkdown`, which only the source can say.

L-general-698, the audit: which dashboard surfaces render markdown. Two widgets do (the week digest card and the
focus note, both through `renderMarkdown`); every other dashboard widget shows stripped plain text (notes via
`stripFrontmatter` and `[[...]]` unwrapping, BL-22-9). The larger
constellation's panel (dash-art-read.js) was a third until it took the note card's own renderer
(L-ui-modernisation-8504). Another must be added here on purpose."""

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
    #: The reading panel draws a note by its card's own renderer, attachments and all, and never writes markup of its
    #: own (L-ui-modernisation-8504: its own cut of the words left a sketch, a file or a recording out).
    reading = (JS / "dash-art-read.js").read_text(encoding="utf-8")
    assert "if (!noteCardBody(text, entry, note.title))" in reading
    assert "innerHTML" not in reading and "insertAdjacentHTML" not in reading
