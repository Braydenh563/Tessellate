"""Source text: in part, the Matching records opener is a browser script, so its lightbox path is read here; the kind pick is asserted by request. The owner, 2026-12-13, Ask with the model off: "notes with a file" answered
"One note has a file" and Matching records listed no file, since the question's
one word, "file", is not in "cab432_lecture_agents.pdf". A word that names a
kind picks the kind; with no other word the newest of it are listed, not read."""

from __future__ import annotations

import pytest

from tests.test_records_all_kinds_1213 import _rows, _seed_item, notebook  # noqa: F401  # the fixture


#: "show my files", "my goals": the app's own list answers those, and its rows are the answer itself.
@pytest.mark.parametrize(("question", "kind"), [("any recordings", "recording")])
def test_a_kind_named_alone_lists_that_kind(notebook, session, question, kind):  # noqa: F811
    ask, ids = notebook
    item = _seed_item(session, kind, ids["note"])
    rows = _rows(ask(question)["meta"][-1])
    assert (kind, item) in rows, rows


def test_notes_with_a_file_are_the_notes_that_have_one(notebook, session):  # noqa: F811
    """Asked of notes, so the notes are the answer, and not each file beside them (L-chat-3660)."""
    ask, ids = notebook
    _seed_item(session, "file", ids["note"])
    assert (None, ids["note"]) in _rows(ask("notes with a file")["meta"][-1])


def test_a_kind_and_a_word_lists_only_the_items_holding_the_word(notebook, session):  # noqa: F811
    from tessellate.api import chat_items

    _ask, ids = notebook
    item = _seed_item(session, "file", ids["note"])
    keys = lambda q: [key for key, _ in chat_items.matched(session, q.split(), q)]  # noqa: E731
    assert ("file", "attachments", item) in keys("files glacier")
    assert ("file", "attachments", item) not in keys("files garden")
    assert ("file", "attachments", item) in keys("file")


def test_a_kind_listed_alone_is_not_read_by_the_answer(session):
    from tessellate.api import chat_items

    listed = [(("file", "attachments", 1), {"title": "a.pdf", "body": "", "by_kind": True})]
    assert chat_items.notes_of(listed) == []


def test_open_file_opens_in_the_app_viewer_not_a_window():
    """The owner, 2026-12-13: Open file on an answer's file opened /files/4 in a new window, which said
    "The app is locked". It opens in the lightbox, which reads PDFs and documents."""
    from pathlib import Path

    #: reply-items.js loads with the replyKit bundle, outside app_js_text.
    js = (Path(__file__).resolve().parents[1] / "frontend/js/reply-items.js").read_text(encoding="utf-8")
    body = js[js.index("function itemsOpen(item)") :][:900]
    assert "openLightbox(" in body and "window.open" not in body, body
