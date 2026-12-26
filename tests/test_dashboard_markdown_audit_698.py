"""Source text: an audit of which files call `renderMarkdown`, which only the source can say.

L-general-698, the audit: which dashboard surfaces render markdown. Two widgets do (the week digest card and the
focus note, both through `renderMarkdown`); every other dashboard widget shows stripped plain text (notes via
`stripFrontmatter` and `[[...]]` unwrapping, BL-22-9). The third caller, added on purpose with the constellation
redesign, is not a widget: the larger view's panel a pressed star's note is read in (dash-art-read.js), through the
same sanitised renderer, the properties block and `[[...]]` taken off first. A fourth must be added here on purpose."""

import re
from pathlib import Path

JS = Path(__file__).resolve().parent.parent / "frontend" / "js"
RENDERERS = {
    "dash-art-read.js": 1,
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
    #: The reading panel renders only what `artWords` gave back, and never writes markup of its own.
    reading = (JS / "dash-art-read.js").read_text(encoding="utf-8")
    assert "const text = texts.has(note.id) ? artWords(texts.get(note.id), note.title) : null;" in reading
    assert "if (text) renderMarkdown(words, text);" in reading
    assert "const lines = stripFrontmatter(content)" in reading and 'return wikiLinks.words(lines.join("\\n").trim());' in reading
    assert "innerHTML" not in reading and "insertAdjacentHTML" not in reading
