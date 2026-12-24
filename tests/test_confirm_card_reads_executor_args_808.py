"""Ledger L-chat-808 (harness audit H-02): the confirm card names exactly what the press will act on.

A card for `archive_note {"id": 3}` read "Archive note #?" while the press archived note 3: the sentence read the call's
own spelling and the executor folded `id` to `note_id`. The sentence, the card's arguments and the executor now read the
arguments once, the same way, and a call that names nothing to act on gets no card.
"""

from __future__ import annotations

import pytest

from tessellate.ai import tools
from tessellate.ai.tools.tool_confirm import confirm_label, confirm_resolves
from tessellate.entry import manager
from tests.test_harness_audit_1206 import _run


def test_the_card_for_an_id_spelled_call_names_the_note_the_executor_will_act_on(session) -> None:
    note = manager.create_entry(session, "Plain note number 1")
    session.commit()
    assert confirm_label("archive_note", {"id": note.id}, session) == "Archive “Plain note number 1”"
    assert confirm_label("archive_note", {"noteId": note.id}) == f"Archive note #{note.id}"
    assert confirm_label("archive_note", {"note_id": note.id}) == f"Archive note #{note.id}"


def test_the_parked_card_carries_the_arguments_the_press_will_run(monkeypatch, session) -> None:
    note = manager.create_entry(session, "Plain note number 1")
    session.commit()
    _ran, cards = _run(monkeypatch, session, "archive it", [[{"name": "archive_note", "arguments": {"id": note.id}}], []])
    assert cards[0]["label"] == "Archive “Plain note number 1”"
    assert cards[0]["arguments"] == {"note_id": note.id}


@pytest.mark.parametrize(
    "name",
    ["archive_note", "delete_note", "restore_note", "edit_note", "export_note", "map_from_note"],
)
def test_the_sibling_note_tools_read_id_the_same_way(name: str) -> None:
    args, _problem = tools.check_arguments(name, {"id": 7})
    assert args.get("note_id") == 7
    assert "#7" in confirm_label(name, {"id": 7}) and confirm_resolves(name, {"id": 7})


@pytest.mark.parametrize("name", ["archive_note", "delete_note", "pin_note", "delete_document", "complete_reminder", "delete_board_item"])
def test_a_call_naming_nothing_to_act_on_gets_no_card(monkeypatch, session, name: str) -> None:
    assert not confirm_resolves(name, {})
    ran, cards = _run(monkeypatch, session, "do it", [[{"name": name, "arguments": {}}], []])
    assert cards == [] and ran == []


def test_an_id_the_executor_cannot_place_gets_no_card_either(monkeypatch, session) -> None:
    """`pin_note` has a chat id too, so a bare `id` folds to nothing: the executor would refuse it, and so does the card."""
    assert not confirm_resolves("pin_note", {"id": 7})
    ran, cards = _run(monkeypatch, session, "pin it", [[{"name": "pin_note", "arguments": {"id": 7}}], []])
    assert cards == [] and ran == []


def test_pinning_a_chat_says_which_chat() -> None:
    assert confirm_label("pin_note", {"chat_id": 4}) == "Pin the chat #4"
    assert confirm_resolves("pin_note", {"chat_id": 4})
