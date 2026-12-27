"""`GET /tags` counts the tags of documents, files, recordings and bookmarks in one read of the tags alone, and the
Library's three totals come from one read. Both go around the ordinary per-table reads, so the rows those leave out
(the bin, another space, a private space with no key loaded) are checked here row for row."""

from __future__ import annotations

import json
from datetime import datetime, timezone

from tessellate.core.database import Attachment, Bookmark, Document, Entry, LinkReason, MediaUpload, Recording
from tessellate.repo import library as library_repo
from tessellate.repo import library_meta


def _per_row(session) -> list[list[str]]:
    """The same answer read a whole row at a time, which is what the one read replaced."""
    kinds = (*library_meta.MODELS, "bookmark")
    return sorted(tags for kind in kinds for row in library_meta._tag_rows(session, kind) if (tags := library_meta._tags(row)))


def _fill(session) -> None:
    both = json.dumps(["garden", "one, two"])
    note = Entry(content="A note")
    session.add(note)
    session.flush()
    session.add_all([
        Document(title="Kept", tags=both), Document(title="No tags"), Document(title="Binned", tags='["binned"]', deleted_at=datetime(2026, 12, 1, tzinfo=timezone.utc)),
        Document(title="Away", tags='["away"]', workspace_id="elsewhere"),
        MediaUpload(filename="a.png", original_name="a.png", tags='["garden"]'),
        Attachment(entry_id=note.id, filename="b.pdf", stored_name="b.pdf", mime="application/pdf", tags='["garden"]'),
        Recording(title="Talk", state="saved", tags='["voice"]'),
        Bookmark(url="https://example.com", title="Marked", tags="garden,link"),
        Bookmark(url="https://example.org", title="Away", tags="away", workspace_id="elsewhere"),
    ])
    session.commit()


def test_the_one_read_answers_what_the_rows_say(session) -> None:
    _fill(session)
    for space in ("default", "all", "elsewhere"):
        session.info["workspace_id"] = space
        assert sorted(library_meta.tag_lists(session)) == _per_row(session), space
    session.info["workspace_id"] = "default"
    counts = library_meta.tag_counts(session)
    assert counts == {"garden": 4, "one, two": 1, "voice": 1, "link": 1}


def test_a_sealed_tag_is_counted_only_while_the_key_is_loaded(session, monkeypatch) -> None:
    from tessellate.core.database_base import SealMe

    key = b"k" * 32
    monkeypatch.setattr(LinkReason, "key_source", staticmethod(lambda: key))
    session.add_all([
        Document(title="Private", is_private=True, tags='["secret"]'),
        Bookmark(url="https://example.com", title="Marked", tags=SealMe("hidden,shut")),
    ])
    session.commit()
    assert library_meta.tag_counts(session) == {"secret": 1, "hidden": 1, "shut": 1}
    session.expire_all()
    monkeypatch.setattr(LinkReason, "key_source", staticmethod(lambda: None))
    assert library_meta.tag_counts(session) == {}


def test_the_library_totals_leave_out_what_the_lists_leave_out(session) -> None:
    _fill(session)
    session.add_all([Entry(content="Draft", is_draft=True), Entry(content="Gone", is_deleted=True), Entry(content="A board", is_board=True)])
    session.commit()
    session.info["workspace_id"] = "default"
    before = library_repo.totals(session)[2]
    marks = ('{"study": {"kind": "deck"}}', '{"study": {"kind": "quiz"}}', '{"study": {"kind": "plan"}}', "not json, study", '{"study": "deck"}', None)
    session.add_all(Document(title="Set", file_type="md", properties=mark) for mark in marks)
    session.commit()
    notes, chats, by_type, sets, meetings = library_repo.totals(session)
    assert (notes, chats, sum(before.values()), sum(by_type.values()), sets, meetings) == (1, 0, 2, 8, 2, 0)
