"""L-chat-1573: /list takes several kinds at once and combines with `edited <span>` and `with <phrase>`.

A bare single kind stays the sentence "list my X" (tests/test_slash_851.py); anything more
is answered by the command itself from the stores, one section per kind.
"""

from __future__ import annotations

from datetime import datetime

import pytest

from tessellate.ai import slash, slash_list
from tessellate.core.database import EntryProperty
from tessellate.entry import manager
from tessellate.repo import documents as documents_repo
from tessellate.repo import reminders as reminders_repo

NOW = datetime(2026, 10, 17, 12, 0)


@pytest.fixture()
def stores(session):
    old = manager.create_entry(session, "# Invoice 12\n\nPay the plumber.")
    new = manager.create_entry(session, "# Golf\n\nNine holes. Invoice for the buggy.")
    other = manager.create_entry(session, "# Camping\n\nA tent.")
    meeting = manager.create_entry(session, "# Standup\n\nInvoice run.")
    for entry, day in ((old, datetime(2026, 9, 1)), (new, datetime(2026, 10, 7)), (other, datetime(2026, 10, 7)), (meeting, datetime(2026, 10, 7))):
        entry.created_at = entry.edited_at = day
    session.flush()
    session.add(EntryProperty(entry_id=meeting.id, key="type", value="Meeting"))
    session.add(EntryProperty(entry_id=meeting.id, key="date", value="7 October", date=datetime(2026, 10, 7)))
    doc_new = documents_repo.create(session, title="Invoice template", content="Bill to", file_type="md")
    doc_old = documents_repo.create(session, title="Recipe", content="Invoice later", file_type="md")
    doc_new.updated_at = datetime(2026, 10, 8)
    doc_old.updated_at = datetime(2026, 8, 1)
    reminders_repo.create(session, text="Pay invoice", due_at=datetime(2026, 10, 20), created_at=datetime(2026, 10, 7))
    session.commit()
    return locals()


def _run(session, typed):
    return slash.answer(session, typed, NOW, typed_only=True)


@pytest.mark.parametrize(
    ("arg", "kinds", "edited", "with_"),
    [
        ("notes documents", ["notes", "documents"], None, None),
        ("notes and documents", ["notes", "documents"], None, None),
        ("notes, boards and mind maps", ["notes", "boards", "mind maps"], None, None),
        ("notes documents edited last week with invoice", ["notes", "documents"], "last week", "invoice"),
        ('notes with "night guard" edited yesterday', ["notes"], "yesterday", "night guard"),
        ("meetings", ["meetings"], None, None),
        ("notes edited since 3 October", ["notes"], "since 3 October", None),
    ],
)
def test_the_argument_is_read_as_kinds_a_span_and_a_phrase(arg, kinds, edited, with_):
    got = slash_list.parse(arg)
    assert got == (kinds, edited, with_)


@pytest.mark.parametrize("arg", ["", "everything", "notes frogs", "edited last week", "with invoice", "notes edited", "notes with"])
def test_an_argument_it_cannot_read_is_none(arg):
    assert slash_list.parse(arg) is None


def test_a_single_plain_kind_stays_the_sentence_and_the_rest_do_not():
    assert slash.spoken("/list notes") == "list my notes"
    assert slash.spoken("/list notes documents") == "/list notes documents"
    assert slash.spoken("/list notes with invoice") == "/list notes with invoice"
    assert slash.spoken("/list meetings") == "/list meetings"


def test_two_kinds_give_two_sections(session, stores):
    said = _run(session, "/list notes documents")
    assert said.index("Notes") < said.index("Documents")
    assert "Golf" in said and "Invoice template" in said and "Recipe" in said


def test_edited_narrows_every_kind_to_the_span(session, stores):
    said = _run(session, "/list notes documents edited last week")
    assert "Golf" in said and "Camping" in said and "Invoice template" in said
    assert "Invoice 12" not in said and "Recipe" not in said


def test_with_narrows_every_kind_to_the_phrase(session, stores):
    said = _run(session, "/list notes documents reminders with invoice")
    assert "Invoice 12" in said and "Golf" in said and "Invoice template" in said and "Recipe" in said and "Pay invoice" in said
    assert "Camping" not in said


def test_edited_and_with_combine(session, stores):
    said = _run(session, "/list notes documents edited last week with invoice")
    assert "Golf" in said and "Invoice template" in said
    assert "Camping" not in said and "Invoice 12" not in said and "Recipe" not in said


def test_meetings_are_the_notes_typed_meeting(session, stores):
    said = _run(session, "/list meetings")
    assert "Standup" in said and "Golf" not in said
    assert "Standup" in _run(session, "/list meetings with invoice")
    assert "no meetings" in _run(session, "/list meetings with zebra").lower()


def test_a_kind_with_nothing_says_so_and_the_others_still_list(session, stores):
    said = _run(session, "/list notes boards with invoice")
    assert "Golf" in said and "No boards" in said


def test_the_guide_names_the_combined_form(session):
    said = _run(session, "/list everything")
    assert "notes, documents, boards, mind maps, reminders or files" in said and "edited" in said and "with" in said
