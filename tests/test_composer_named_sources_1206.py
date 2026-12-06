"""Every document, board and map an answer names opens on click (L-chat-309).

The owner, 2026-12-06, model off, "what did I write on november 11": the date
answer listed "Document **Diagram 2026-11-11 07:10 l0xb** (11 November)" as
plain bold text, with no link and no source card ("can I access that
diagram?? did I delete it??"). Worse, its grounding row carried the
document's id with no kind, so the page read it as note 1, another note.

Fixed clock: Sunday 6 December 2026, 10:00.
"""

from __future__ import annotations

import re
from datetime import date, datetime

import pytest

from tessellate.core import clock
from tessellate.core.database import Document
from tessellate.entry import manager
from tests._clock import pin_clock
from tests.test_composer_route_688 import _ask

NOW = datetime(2026, 12, 6, 10, 0)
TODAY = NOW.date()
DAY = "what did I write on november 11"


@pytest.fixture(autouse=True)
def _fixed_now(monkeypatch):
    pin_clock(monkeypatch, NOW)
    monkeypatch.setattr(clock, "today", lambda: TODAY)


@pytest.fixture
def notebook(session):
    """Note 1 is a golf note made the week before; document 1 is the diagram made on 11 November."""
    entry = manager.create_entry(session, "Golf\n\nPlayed nine holes with Dad.")
    entry.created_at = datetime(2026, 11, 3, 10, 0)
    session.commit()
    manager.record_dates(session, entry, now=entry.created_at)
    session.add(Document(title="Diagram 2026-11-11 07:10 l0xb", content="graph TD\n  A[Start] --> B", created_at=datetime(2026, 11, 11, 7, 10)))
    session.commit()
    return entry


def _doc_id(session) -> int:
    return session.query(Document).one().id


def test_a_document_in_a_date_answer_is_a_link(client, notebook, session):
    said = _ask(client, DAY, history=[])["text"]
    assert re.search(rf"\[\*\*Diagram 2026-11-11 07:10 l0xb\*\*\]\(#/docs/{_doc_id(session)}\)", said), said


def test_its_source_row_is_the_document_never_a_note(client, notebook, session):
    rows = [r for e in _ask(client, DAY, history=[]).get("grounding", []) for r in e.get("sentences") or []]
    mine = [r for r in rows if "Diagram" in str(r.get("label") or r.get("title") or r.get("sentence"))]
    assert mine and all(r.get("kind") == "document" and r.get("note_id") == _doc_id(session) for r in mine), rows
    assert not any(r.get("note_id") == notebook.id and r.get("kind") in (None, "note") for r in rows), rows


@pytest.mark.parametrize(("kind", "address"), [("document", "#/docs/7"), ("board", "#/library/board/7"), ("map", "#/library/board/7")])
def test_every_source_kind_the_composer_names_links_to_itself(kind, address):
    """The class: `name()` links whatever it names that is not a note, by the source's own id (`source_id`
    where the composer keyed it apart from a note of the same id)."""
    from tessellate.ai.composer_answer import _Answer
    from tessellate.ai.composer_read import read_note

    view = read_note({"id": -1_000_003, "source_id": 7, "content": "Plan\n\nStart, then build.", "kind": kind,
                      "created_at": datetime(2026, 11, 11, 8, 0)}, 0)
    out = _Answer({view.id: view}, TODAY).name(view)
    assert out.text == f"[**Plan**]({address})", out.text


def test_a_note_keeps_its_bold_name():
    from tessellate.ai.composer_answer import _Answer
    from tessellate.ai.composer_read import read_note

    view = read_note({"id": 3, "content": "Plan\n\nStart, then build.", "created_at": datetime(2026, 11, 11, 8, 0)}, 0)
    assert _Answer({view.id: view}, TODAY).name(view).text == "**Plan**"
