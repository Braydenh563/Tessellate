"""L-general-5501: a document commented on here and edited later on the other computer keeps the comments of both."""

from __future__ import annotations

import pytest

from tests.test_sync_carries_1222 import keyed  # noqa: F401
from tests.test_sync_segments import _at, pair  # noqa: F401
from tests.test_sync_spaces_1222 import document
from tessellate.core import docthreads
from tessellate.core.database import Document
from tessellate.entry import manager, private_space

TEXT = "# Plan\n\nLime plaster for the hall.\n\nPaint it in May."


def thread(ident: str, text: str, at: str = "2026-01-01T10:00:00Z", **more: object) -> dict:
    return {"id": ident, "key": f"{ident}.0", "author": "me", "at": at, "text": text, "replies": [], **more}


def put(book, text: str, threads: list[dict], minute: int) -> None:  # noqa: ANN001
    book.session.expire_all()
    [doc] = book.session.query(Document)
    doc.content, doc.threads = text, docthreads.dump(threads)
    manager.log_action(book.session, "edited", "document", doc.id, "typed")
    book.session.commit()
    doc.updated_at = _at(minute)
    book.session.commit()


def seen(book) -> tuple[str, dict]:  # noqa: ANN001
    book.session.expire_all()
    [doc] = book.session.query(Document)
    return doc.content, {t["text"]: t for t in docthreads.load(doc.threads)}


@pytest.mark.parametrize("private", [False, True])
@pytest.mark.parametrize("here, there", [(5, 9), (9, 5)])
def test_a_comment_made_on_either_computer_is_on_both(keyed, here, there, private):  # noqa: F811
    a, b, sync, keys = keyed
    document(a, "Plan", 1)
    put(a, TEXT, [], 1)
    if private:
        private_space.switch(a.session, a.session.query(Document).one(), True)
        a.session.commit()
    sync(b), sync(a)
    keys.at(b)
    put(b, TEXT.replace("the hall.", "the ==hall==. %%which one?%%").replace("==. %%which one?%%", "== %%which one?%%."), [thread("t1", "which one?")], here)
    keys.at(a)
    put(a, TEXT.replace("May", "June") + "\n\n%%or July%%", [thread("t2", "or July")], there)
    for _ in range(2):
        sync(b), sync(a)
    text = {}
    for book in (a, b):
        keys.at(book)
        text[book], threads = seen(book)
        assert set(threads) == {"which one?", "or July"}
        assert "==hall== %%which one?%%" in text[book] and "%%or July%%" in text[book]
        assert not any(t["resolved"] for t in threads.values())
    assert text[a] == text[b] and ("June" in text[a]) == (there > here)
    keys.at(b)
    assert sync(b)["applied"] == 0 and sync(b)["conflicts"] == 0


def test_answers_to_one_comment_are_joined(keyed):  # noqa: F811
    a, b, sync, keys = keyed
    document(a, "Plan", 1)
    text = TEXT + " %%sure?%%"
    put(a, text, [thread("t1", "sure?")], 1)
    sync(b), sync(a)
    keys.at(b)
    put(b, text, [thread("t1", "sure?", replies=[{"author": "b", "at": "2026-01-02", "text": "yes"}])], 5)
    keys.at(a)
    put(a, text, [thread("t1", "sure?", replies=[{"author": "a", "at": "2026-01-03", "text": "no"}])], 9)
    sync(b), sync(a)
    for book in (a, b):
        keys.at(book)
        assert [r["text"] for r in seen(book)[1]["sure?"]["replies"]] == ["yes", "no"]


def test_one_removed_there_with_nothing_changed_here_stays_removed(keyed):  # noqa: F811
    a, b, sync, keys = keyed
    document(a, "Plan", 1)
    put(a, TEXT + " %%sure?%%", [thread("t1", "sure?")], 1)
    sync(b), sync(a)
    keys.at(a)
    put(a, TEXT, [], 9)
    sync(b)
    keys.at(b)
    assert seen(b) == (TEXT, {})


def test_a_remark_finds_its_place_in_a_changed_text():
    mine = "one\n%%alone%%\ntwo words %%after%%\ngone %%lost%%"
    threads = docthreads.dump([thread(t, t) for t in ("alone", "after", "lost")])
    text, stored = docthreads.together(("zero\none\ntwo words\nthree", ""), (mine, threads))
    assert text == "zero\none\n%%alone%%\ntwo words %%after%%\nthree\n\n%%lost%%\n"
    assert [t["id"] for t in docthreads.load(stored)] == ["alone", "after", "lost"]
    assert docthreads.together((text, stored), (mine, threads)) == (text, stored)
