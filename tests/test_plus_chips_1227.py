"""A "+3" says three more of what (w-importundo, 2026-12-27): a bare number beside a row of chips read as a count of nothing."""

from __future__ import annotations

from tests._app_js import frontend_text


def test_a_notes_line_names_what_folded_however_it_folded():
    late = frontend_text("note-cards-late.js")
    said = late[late.index("noteMetaFit.say = "):][:700]
    assert 'setAttribute("aria-label", ' in said and 'nounCount(fold.length, "more tag", "more tags")' in said and "more.title" in said
    #: The phone's line is born folded, before any fit: it had the number alone until the first resize.
    born = late[late.index("noteMetaFit.observe = "):][:700]
    assert "noteMetaFit.say(more, " in born
    assert late.count("firstChild.textContent = `+") == 2, "the chip's words are written in one place, and while measuring"


def test_a_row_of_files_or_pictures_says_more_of_what():
    kit = frontend_text("answer-kit.js")
    assert 'nounCount(files.length - 3, "more file", "more files")' in kit
    assert 'nounCount(pictures.length - GROUNDING_THUMBS, "more picture", "more pictures")' in frontend_text("answer-cite.js")
    assert "+${named.length - 3} more" in frontend_text("library-contents.js")
