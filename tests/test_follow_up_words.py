"""A reminder or label taken from a note carries its words, not its Markdown (L-general-7352)."""

from __future__ import annotations

import json
import shutil

import pytest

from tests._js_run import JS, function, run

pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="needs node")


def _const(file: str, head: str, end: str) -> str:
    source = (JS / file).read_text(encoding="utf-8")
    start = source.index(head)
    return source[start : source.index(end, start) + len(end)]


def _follow_up(entry: dict) -> str:
    lifted = [
        _const("notes-list.js", "const INLINE_MD =", ";\n"),
        _const("shell-reminders.js", "const wikiLinks = {", "\n};\n"),
        *(function("shell-reminders.js", n) for n in ("clipText", "stripFrontmatter", "stripBlockIds", "previewBlocks", "notePreviewText")),
        function("markdown.js", "footnoteMarks"),
        *(function("chat-attach.js", n) for n in ("flattenNoteMarkdown", "noteNamePlain")),
        _const("note-cards-late.js", "noteNamePlain.followUp = ", "\n};\n"),
    ]
    return run("\n".join(lifted), "", f"return noteNamePlain.followUp({json.dumps(entry)});")


def test_a_heading_note_is_named_by_its_words() -> None:
    assert _follow_up({"content": "# Sourdough log\n\nLoaf 6 **rose** well"}) == "Follow up: Sourdough log"
    assert _follow_up({"content": "---\ntype: x\n---\n- [ ] ring [[Sam]] about the *boiler*"}) == "Follow up: ring Sam about the boiler"


def test_a_long_line_is_cut_at_a_word() -> None:
    said = _follow_up({"content": "word " * 40})
    assert said.endswith("word…") and len(said) <= len("Follow up: ") + 60


def test_a_private_note_gives_none_of_its_words() -> None:
    assert _follow_up({"content": "zqxcanary", "is_private": True}) == "Follow up: private note"
