"""L-chat-672: one word count for a document, in the list, the card and the editor's dock.

The expected numbers were measured with the editor's own `docPlainText` and `wordCount` (node, 2026-12-20)."""

from __future__ import annotations

import pytest

from tessellate.ai.tools import documents as tools
from tessellate.core import cjk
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
