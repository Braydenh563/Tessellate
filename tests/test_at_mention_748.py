"""Source text: the menu is caret-and-DOM code; the app run is scratchpad-driven.

At-mention for people (L-general-748): "@" at a word start opens the editor's menu.
2026-12-22, the owner: "I cant write @ and then have a dropdown appear for auto filling
contacts or an option to create a new one". The rows were the people of the notes alone
and wrote plain text; they are the contacts first now, and a pick writes a link. What the
menu holds and when it opens are run in test_mention_menu_1222.py; the wiring is here.
"""

from __future__ import annotations

from pathlib import Path

from tessellate.ai import help_chat

JS = Path(__file__).resolve().parents[1] / "frontend" / "js"


def _read(name: str) -> str:
    return (JS / name).read_text(encoding="utf-8")


def test_the_at_sign_opens_the_one_menu_beside_slash_and_brackets():
    src = _read("editor.js")
    assert 'kind ? ["/", "[[", "@"] : ["@"]' in src, "a box with no blocks of its own still takes a mention"
    assert "editorPeopleRows(token.fragment, textarea)" in src


def test_the_rows_are_read_again_at_every_opening():
    src = _read("editor.js")
    load = src[src.index("editorPeopleRows.load = ") :]
    load = load[: load.index("\n  });")]
    assert "mentionRefresh()" in load and "editorRefreshMenu()" in load, "a contact made a second ago is there"
    assert '"/contacts/people"' in _read("mention.js")


def test_the_guide_names_it():
    topic = next(t for t in help_chat.HELP_TOPICS if t["id"] == "entities")
    assert "@" in topic["body"] and "Type @" in topic["body"]
