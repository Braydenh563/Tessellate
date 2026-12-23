"""Characterisation of tools.documents._get_document (complexity seed L-world-class-916):
the refusal, the three ways the text is cut (ranked snippets, text around the term, head) and each label."""

from __future__ import annotations

import pytest

from tessellate.ai import tools
from tessellate.ai.tools import documents
from tessellate.ai.tools._common import DOCUMENT_CHARS, ToolError
from tessellate.core import deps
from tessellate.core.database import Document

SNIPPETS = " (extracted snippets for query)"
AROUND = " (text around your search term)"


class _Vectors:
    """Embeds a text as [1, 0] when it mentions 'alpha', else [0, 1]; a text that says 'none' has no vector."""

    def embed_text(self, text):
        if "none" in text:
            return None
        return [1.0, 0.0] if "alpha" in text else [0.0, 1.0]

    def backend_id(self):
        return "fake"


class _NoEmbeddings:
    def embed_text(self, text):
        return None


def _doc(session, content, title="T"):
    row = Document(title=title, content=content)
    session.add(row)
    session.commit()
    return row


def _read(session, doc, **args):
    return tools.TOOLS["get_document"].handler(session, {"document_id": doc.id, **args})


def test_a_missing_document_is_refused(session):
    with pytest.raises(ToolError, match="No document with id 99999"):
        tools.TOOLS["get_document"].handler(session, {"document_id": 99999})


def test_no_query_returns_the_head_and_the_label_says_how_much(session):
    doc = _doc(session, "word " * 5000, title="Long one")
    got = _read(session, doc)
    assert got["id"] == doc.id and got["title"] == "Long one"
    assert got["content"] == doc.content[:DOCUMENT_CHARS]
    assert got["truncated"] is True and got["words"] == 5000
    assert got["label"] == "ph:file-text Read the document “Long one”, the first 12,000 of 25,000 characters"


def test_a_short_document_is_not_truncated(session):
    got = _read(session, _doc(session, "tiny text"))
    assert got["content"] == "tiny text" and got["truncated"] is False and got["words"] == 2


def test_a_query_ranks_the_paragraphs_and_keeps_the_best_three(session, monkeypatch):
    monkeypatch.setattr(deps, "get_embeddings", _Vectors)
    paras = [f"{'alpha' if i in (1, 3, 5, 6) else 'beta'} paragraph number {i} with padding" for i in range(8)]
    doc = _doc(session, "\n\n".join(paras))
    got = _read(session, doc, query="alpha")
    parts = got["content"].split("\n\n...\n\n")
    assert len(parts) == 3 and all("alpha" in p for p in parts)
    assert got["label"].endswith(SNIPPETS) and got["truncated"] is True


def test_short_paragraphs_are_not_candidates(session, monkeypatch):
    monkeypatch.setattr(deps, "get_embeddings", _Vectors)
    doc = _doc(session, "alpha\n\nbeta\n\n" + "a long beta paragraph that is long enough")
    got = _read(session, doc, query="alpha")
    assert got["content"] == "a long beta paragraph that is long enough"
    assert got["label"].endswith(SNIPPETS)


def test_chunks_with_no_vector_are_skipped(session, monkeypatch):
    monkeypatch.setattr(deps, "get_embeddings", _Vectors)
    doc = _doc(session, "none of this paragraph embeds at all\n\nalpha paragraph that does embed fine")
    got = _read(session, doc, query="alpha")
    assert got["content"] == "alpha paragraph that does embed fine"


def test_no_vector_for_the_query_falls_to_the_text_around_the_term(session, monkeypatch):
    monkeypatch.setattr(deps, "get_embeddings", _NoEmbeddings)
    doc = _doc(session, ("filler " * 600) + "the launch date is March 3rd" + (" filler" * 600))
    got = _read(session, doc, query="Launch Date")
    assert "launch date is March 3rd" in got["content"]
    assert got["label"].endswith(AROUND)


def test_a_query_absent_from_the_text_falls_to_the_head(session, monkeypatch):
    monkeypatch.setattr(deps, "get_embeddings", _NoEmbeddings)
    doc = _doc(session, "word " * 5000)
    got = _read(session, doc, query="zebra")
    assert got["content"] == doc.content[:DOCUMENT_CHARS]
    assert got["label"] == "ph:file-text Read the document “T”, the first 12,000 of 25,000 characters"


def test_a_document_with_no_long_paragraph_falls_to_the_term(session, monkeypatch):
    monkeypatch.setattr(deps, "get_embeddings", _Vectors)
    got = _read(session, _doc(session, "see alpha here"), query="alpha")
    assert got["label"].endswith(AROUND)


def test_an_imported_document_marks_the_turn_as_outside_text(session, monkeypatch):
    marks = []
    monkeypatch.setattr(documents.manager, "document_came_from_outside", lambda s, i: True)
    monkeypatch.setattr(documents, "mark_outside", lambda: marks.append(1))
    _read(session, _doc(session, "text"))
    assert marks == [1]
    monkeypatch.setattr(documents.manager, "document_came_from_outside", lambda s, i: False)
    _read(session, _doc(session, "text"))
    assert marks == [1]
