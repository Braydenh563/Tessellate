"""Lists and stats asked in words (L-chat-744, deep audit composer C-16): the category with the fewest notes, the link
count, and a document's word count by its hyphenated name. Fixed clock."""

from __future__ import annotations

from tests._clock import pin_clock
from tests._seed_chat8 import NOW, seed, seed_open_work
from tests.test_chat_quiz_route_l283 import _chat


def _seeded(session, monkeypatch):
    pin_clock(monkeypatch, NOW)
    seed(session)
    seed_open_work(session)
    from tessellate.core.database import Entry, EntryLink

    ids = [e.id for e in session.query(Entry).order_by(Entry.id).all()]
    for a, b in ((ids[0], ids[1]), (ids[2], ids[3]), (ids[3], ids[4])):
        session.add(EntryLink(source_entry_id=a, target_entry_id=b))
    session.commit()


def test_fewest_category_names_the_smallest(client, session, monkeypatch):
    _seeded(session, monkeypatch)
    said = _chat(client, "which category has the fewest notes?")["text"]
    assert "Personal" in said and "Uni" in said and "Money" not in said, said
    assert "fewest" in said and "couldn't find" not in said, said


def test_least_and_smallest_category_read_the_same(client, session, monkeypatch):
    _seeded(session, monkeypatch)
    said = _chat(client, "what is my smallest category")["text"]
    assert "Personal" in said and "Money" not in said, said


def test_link_count_is_a_number_not_web_search(client, session, monkeypatch):
    _seeded(session, monkeypatch)
    said = _chat(client, "how many links are there")["text"]
    assert "3 links" in said and "web search" not in said, said


def test_document_words_by_hyphenated_name(client, session, monkeypatch):
    _seeded(session, monkeypatch)
    said = _chat(client, "how many words is test-checklist?")["text"]
    assert "Test checklist" in said and "words" in said and "You have 1 checklist" not in said, said


def test_document_title_outranks_a_note_that_mentions_the_words(client, session, monkeypatch):
    _seeded(session, monkeypatch)
    from tessellate.repo import documents as documents_repo

    documents_repo.create(session, title="Report", content="# Report\n\n" + "word " * 99, file_type="md")
    session.commit()
    said = _chat(client, "how many words in Report")["text"]
    #: The title line is the document's name, not one of its words (L-chat-7403): 99, not the note that names it.
    assert "#/docs/" in said and "100 words" in said, said
