"""Source text: the menu is caret-and-DOM code; the app run is scratchpad-driven.

At-mention for people (L-general-748): "@" at a word start opens the editor's
menu with the people the notebook knows (entities of kind person, by name or
alias), in the note box, documents and chat. Choosing one writes "@Name ".
"""

from __future__ import annotations

from pathlib import Path

from tessellate.ai import help_chat

JS = Path(__file__).resolve().parents[1] / "frontend" / "js"


def _read(name: str) -> str:
    return (JS / name).read_text(encoding="utf-8")


def test_the_at_sign_is_a_trigger_only_at_a_word_start():
    src = _read("editor.js")
    assert 'for (const trigger of ["/", "[[", "@"])' in src
    rule = src[src.index("editorTokenAt.closed = "):]
    rule = rule[: rule.index("\n};")]
    assert '"@"' in rule and r"\s" in rule, "an address like a@b.com must not open it"


def test_the_rows_are_people_by_name_or_alias_and_write_the_name():
    src = _read("editor-selection-bar.js")
    body = src[src.index("function editorPeopleMatches") :]
    body = body[: body.index("\n}\n")]
    assert '"/entities"' in src and 'kind === "person"' in body and "aliases" in body
    assert "markdown: `@${" in body


def test_the_guide_names_it():
    topic = next(t for t in help_chat.HELP_TOPICS if t["id"] == "entities")
    assert "@" in topic["body"] and "Type @" in topic["body"]
