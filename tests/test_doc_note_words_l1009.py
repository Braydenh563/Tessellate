"""Note titles and tags are known words for the document grammar filter (L-general-1009)."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from tests._app_js import frontend_text

pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="node is not available")


def test_titles_and_tags_are_words_the_checker_knows(tmp_path: Path) -> None:
    js = frontend_text("documents-prose-grammar.js")
    start = js.index("function docNoteWords()")
    source = js[start : js.index("\n}\n", start) + 3]
    script = tmp_path / "words.js"
    script.write_text(
        "const noteNamePlain = (c) => String(c).split('\\n')[0].replace(/^#+\\s*/, '');\n"
        "const allEntries = [{ content: '# Zorblax launch', tags: ['kanbanish'] }, { content: '# Secretword', tags: [], is_private: true }];\n"
        + source
        + "\nconst words = docNoteWords();\n"
        "console.log(JSON.stringify([words.has('zorblax'), words.has('kanbanish'), words.has('secretword'), docNoteWords() === words]));\n",
        encoding="utf-8",
    )
    out = subprocess.run(["node", str(script)], capture_output=True, text=True, check=True)
    assert json.loads(out.stdout) == [True, True, False, True]
