"""Source text: the drawing functions are lifted out of the page's scripts and run in node, as no browser runs in this suite.

A note's own file named by its path beside the note, as Obsidian and Notion write it (w-importundo, 2026-12-27).

Found driving an import: `![The gate](pics/gate.png)` showed those characters in the note, with the picture on a card
under them, while `![[gate.png]]` drew it in place and then again as a card with its own thumb when written the other way.
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

from tests._app_js import frontend_text

LATE = Path(__file__).resolve().parent.parent / "frontend" / "js" / "notes-list-late.js"
FILES = [{"id": 2, "filename": "gate.png", "is_image": True}, {"id": 3, "filename": "My plan.pdf", "is_image": False}, {"id": 4, "filename": "50%.png", "is_image": True}]


def _run(call: str) -> object:
    source = LATE.read_text(encoding="utf-8")
    start = source.index("noteFileElement.find = ")
    body = source[start: source.index("// The inline half:", start)]
    script = (f"const wikiLinkTarget = (n) => n.split('|')[0]; const noteFileElement = {{}}; {body}\nconst files = {json.dumps(FILES)};"
              f"console.log(JSON.stringify({call}))")
    return json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True, timeout=30).stdout)


def test_a_path_beside_the_note_is_its_own_file():
    asked = {
        "pics/gate.png": 2, "gate.png": 2, "./pics/Gate.PNG": 2, "../files/My%20plan.pdf": 3, "<files/My plan.pdf>": 3,
        'pics/gate.png "At dusk"': 2, "files/My%20plan.pdf#page=2": 3, "pics/50%.png": 4,
        "https://example.com/gate.png": None, "/media/gate.png": None, "#gate.png": None, "javascript:gate.png": None, "mailto:gate.png": None,
        "pics/other.png": None, "": None,
    }
    found = _run(f"{json.dumps(list(asked))}.map((a) => noteFileElement.beside(a, files)?.id ?? null)")
    assert dict(zip(asked, found)) == asked


def test_each_way_of_showing_a_file_counts_as_shown():
    drawn = "[...noteFileElement.drawn({}, files)]"
    assert _run(drawn.format(json.dumps("a ![The gate](pics/gate.png) b"))) == [2]
    assert _run(drawn.format(json.dumps("![[pics/gate.png|300]] and ![x](/files/3)"))) == [2, 3]
    assert _run(drawn.format(json.dumps("[The gate](pics/gate.png) and [[gate.png]] are links"))) == []


def test_the_note_text_asks_for_it():
    assert "noteFileElement?.own(imageUrl, linkUrl, linkText)" in frontend_text("notes-list.js")
    assert "noteFileElement.drawn(entry.content" in frontend_text("entry-card.js")
