"""Source text: the desk window is a native webview page, so Quick search's row rules are read from its script.
L-chat-804: notes come before chats, a chat that repeats an earlier title is folded, emphasis markers are stripped
and the kind is a word apart from the text for a screen reader."""
from pathlib import Path

JS = (Path(__file__).resolve().parents[1] / "frontend" / "js" / "desk-companion.js").read_text(encoding="utf-8")


def test_notes_come_before_chats_and_a_repeated_chat_title_is_folded():
    body = JS.split("function deskOrder(hits)")[1].split("\n  }\n")[0]
    assert 'hit.kind === "chat" ? 1 : 0' in body and "seen.has(key)" in body
    assert "deskOrder(body.hits || [])" in JS


def test_bold_markers_are_stripped_and_the_kind_is_apart_from_the_words():
    assert r"(\*\*|__)(.+?)\1" in JS
    assert "createTextNode(` ${words}`)" in JS
