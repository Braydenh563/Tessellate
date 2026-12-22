"""Source text: the desk's locked state needs a browser, a private note and a shut vault, which no unit test holds
(driven by hand 2026-12-22: the password is asked for, and the note is filed private)."""

from __future__ import annotations

import re
from pathlib import Path

JS = Path(__file__).parents[1] / "frontend" / "js"


def _body(name: str) -> str:
    js = "".join((JS / f).read_text(encoding="utf-8") for f in ("note-edit-kept.js", "writing-desk.js"))
    return js[js.index(name) :][:4500]


def test_a_refused_desk_says_what_opens_it_and_save_asks_for_the_password():
    held = _body("async function holdDraft(key, text)")
    assert re.search(r"error\.status === 409 \? null : false", held[:1200]), "a locked refusal reads as a lost connection"
    sent = _body("async function sendDesk()")
    assert sent.index("slot.locked = answer === null") < sent.index("deskNotKept(DESK_LOCKED)")
    save = _body("async function saveDraftAsNote(")
    assert save.index("await openForDesk()") < save.index("ph:spin Saving")


def test_a_shut_vault_is_not_read_as_words_that_need_a_note_of_their_own():
    save = _body("async function saveDraftAsNote(")
    assert "error.status !== 409 || (await refusedShut(error))" in save
