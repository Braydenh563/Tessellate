"""L-chat-672: one word count for a document, in the list, the card and the editor's dock.

The expected numbers were measured with the editor's own `docPlainText` and `wordCount` (node, 2026-12-20)."""

from __future__ import annotations

import pytest

from tessellate.ai.tools import documents as tools
from tessellate.core import cjk, text_memo
from tessellate.core.database import Document

SAMPLES = [
    ("# Title\n\nSome **bold** words and a [link text](https://x.org/a) here.\n\n- one\n- two\n1. three\n\n---\n\n| a | b |\n|---|---|\n| c | d |\n", 16),
    ("---\ntitle: x\n---\nBody text here.\n\n```py\nprint(1)\n```\n\nAfter fence %%hidden words%% end ![img](a.png) see https://example.com/p now.", 8),
    ("> [!note] Callout title\n> body words\n\n- [ ] task one\n- [x] task two", 8),
    ("日本語のテキスト and english words", 11),
]


@pytest.mark.parametrize(("text", "words"), SAMPLES)
def test_the_prose_count_is_the_editors(text, words):
    assert cjk.prose_word_count(text) == words


def test_list_get_and_summary_say_one_count(session):
    from tessellate.api.routes_documents import _summary

    text = SAMPLES[0][0]
    doc = Document(title="test-checklist", content=text)
    session.add(doc)
    session.commit()
    got = tools._get_document(session, {"document_id": doc.id})
    assert got["words"] == _summary(doc)["words"] == SAMPLES[0][1]


def test_an_unchanged_document_is_counted_once_and_an_edit_again(monkeypatch):
    """The Library list and every open counted each document again: 7 ms of a 50,000-word one."""
    text_memo.forget()
    counted = []
    real = cjk._count_prose
    monkeypatch.setattr(cjk, "_count_prose", lambda plain: counted.append(1) or real(plain))
    assert [cjk.prose_word_count(t) for t in ("three small words", "three small words", "three small words more")] == [3, 3, 4]
    assert len(counted) == 2
    assert "small" not in str(list(cjk._COUNTS._rows.items())), "the table holds no word of the document"
    text_memo.forget()
    assert cjk.prose_word_count("three small words") == 3 and len(counted) == 3, "a sealed note empties it"
