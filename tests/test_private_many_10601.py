"""Source text: which request each page sends, and the words on a button, are the page's own. L-general-10601: many notes are sealed, or opened
again, in one request. One a note, a page closed part way through the Undo left some private and some not."""

from __future__ import annotations

import pytest

from tessellate.core import vault
from tessellate.core.database import Entry
from tests._app_js import JS_DIR


def _note(client, words):
    return client.post("/entries", json={"content": words}).json()["id"]


def _private(client, ids, on):
    return client.post("/entries/privacy-many", json={"ids": ids, "private": on})


def test_many_notes_are_sealed_and_opened_in_one_change(client, session, open_vault):
    ids = [_note(client, f"the {word} plan") for word in ("red", "green", "blue")]
    assert _private(client, ids, True).json() == {"changed": ids}
    session.expire_all()
    assert all(session.get(Entry, one).is_private and "plan" not in session.get(Entry, one).content for one in ids)
    assert _private(client, ids, False).json() == {"changed": ids}
    session.expire_all()
    assert [session.get(Entry, one).content for one in ids] == ["the red plan", "the green plan", "the blue plan"]


def test_those_already_so_gone_or_in_the_bin_are_left_out(client, session, open_vault):
    a, b, binned = (_note(client, word) for word in ("one note", "two note", "three note"))
    _private(client, [a], True)
    client.delete(f"/entries/{binned}")
    assert _private(client, [a, b, binned, 999_999], True).json() == {"changed": [b]}
    session.expire_all()
    assert not session.get(Entry, binned).is_private


def test_the_undo_of_make_all_private_is_the_same_notes(client, session, open_vault):
    before = _note(client, "already shut")
    _private(client, [before], True)
    ids = [_note(client, "alpha"), _note(client, "beta")]
    sealed = client.post("/entries/make-all-private", json={"confirm": True}).json()["ids"]
    assert sealed == ids
    _private(client, ids, False)
    session.expire_all()
    assert session.get(Entry, before).is_private, "one that was private before stays private"
    assert not any(session.get(Entry, one).is_private for one in ids)


def test_a_shut_vault_changes_nothing(client, session):
    vault.close()
    note = _note(client, "plain words")
    assert _private(client, [note], True).status_code == 409
    session.expire_all()
    assert session.get(Entry, note).content == "plain words"


def test_a_failure_part_way_changes_none(client, session, open_vault, monkeypatch):
    from tessellate.entry import manager_private

    ids = [_note(client, "first"), _note(client, "second")]
    real = manager_private.set_private

    def fails_on_the_second(session, entry, private, at=""):
        if entry.id == ids[1]:
            raise RuntimeError("disk")
        return real(session, entry, private, at)

    monkeypatch.setattr(manager_private, "set_private", fails_on_the_second)
    with pytest.raises(RuntimeError):
        _private(client, ids, True)
    session.rollback()
    session.expire_all()
    assert [session.get(Entry, one).is_private for one in ids] == [False, False]


def test_no_page_seals_many_notes_one_request_at_a_time():
    for name in ("private-check.js", "settings-controls.js", "batch-more.js"):
        words = (JS_DIR / name).read_text(encoding="utf-8")
        assert '"/entries/privacy-many"' in words and "/privacy`" not in words, name


def test_a_question_s_button_says_the_whole_act():
    """The button took the question's verb alone: "Make 5 notes private?" was answered by a red "Make"."""
    dialogs = (JS_DIR / "dialogs.js").read_text(encoding="utf-8")
    verbs = dialogs.split('new Set(', 1)[1].split('"', 2)[1].split()
    assert "delete" in verbs and "make" not in verbs
    for name in ("batch-more.js", "entry-menu.js"):
        assert '{ confirmLabel: "Make private", danger: false }' in (JS_DIR / name).read_text(encoding="utf-8"), name
