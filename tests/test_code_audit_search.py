"""L-documents-226: a language's name finds that language's code files."""

from __future__ import annotations

from types import SimpleNamespace

from tessellate.search import index_kinds


def _doc(file_type: str):
    return SimpleNamespace(title="t", content="x", file_type=file_type, deleted_at=None, is_private=False, workspace_id="default", archived_at=None, created_at=None)


def test_a_code_file_is_filed_under_its_languages_name():
    row = index_kinds._document_row(_doc("py"), "code")
    assert row is not None and "Python" in row.tags and "py" in row.tags.split()


def test_a_prose_document_gets_no_language_name():
    row = index_kinds._document_row(_doc("md"), "document")
    assert row is not None and row.tags == "md"
