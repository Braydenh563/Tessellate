"""Validation copy and the memory cap (audit 1031 BK8, HR13).

A bad request is answered in the person's words: the field by its label and
the limit in the message, never pydantic's text or a code name. One preference
cap is shared by the field, the route and the tool.
"""

from __future__ import annotations

import re
from pathlib import Path

from tessellate.ai import memory, tools
from tessellate.core import validation_copy

ROOT = Path(__file__).resolve().parents[1]


def test_a_bad_reminder_time_names_the_time_not_the_column(client):
    reply = client.post("/reminders", json={"text": "x", "due_at": "not a time"})
    body = reply.json()
    assert reply.status_code == 422
    assert "due at" not in body["detail"]
    assert body["detail"] == "The due time isn't a date or time that can be read."


def test_a_long_category_says_the_limit_not_the_library(client):
    reply = client.post("/categories", json={"name": "x" * 5000})
    body = reply.json()
    assert reply.status_code == 422
    assert "String should" not in reply.text
    assert re.search(r"at most [\d,]+ characters", body["detail"]), body["detail"]
    assert "String should" not in body["fields"][0]["message"]


def test_a_too_large_document_says_the_limit(client):
    made = client.post("/documents", json={"title": "d", "content": ""})
    assert made.status_code in (200, 201)
    reply = client.put(f"/documents/{made.json()['id']}", json={"content": "x" * 500_001})
    assert reply.status_code == 422
    assert "500,000 characters" in reply.json()["detail"]


def test_sentences_per_error_type():
    s = validation_copy.sentence
    assert s("string_too_long", "name", {"max_length": 80}) == "The name can be at most 80 characters."
    assert s("string_too_short", "text", {"min_length": 1}) == "The text can't be empty."
    assert s("greater_than_equal", "offset", {"ge": 0}) == "Offset must be 0 or more."
    assert s("less_than", "limit", {"lt": 5}) == "Limit must be less than 5."
    assert s("int_parsing", "entry_id") == "The note id must be a whole number."
    assert s("list_type", "tags") == "Check the tags and try again."
    for out in (s("missing", "due_at"), s("string_too_long", "q", {"max_length": 9})):
        assert "\u2014" not in out and "!" not in out


def test_the_input_is_never_read():
    detail, fields = validation_copy.describe([{"type": "string_too_long", "loc": ("body", "x"), "input": "SECRET", "ctx": {"max_length": 3}}])
    assert "SECRET" not in detail and fields[0]["field"] == "x"


def test_one_memory_cap_in_the_field_the_route_and_the_tool(client):
    html = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    field = re.search(r'<textarea rows="1" id="memory-new"[^>]*maxlength="(\d+)"', html)
    assert field and int(field.group(1)) == memory.MAX_PREFERENCE_CHARS
    assert tools.MAX_PREFERENCE_CHARS == memory.MAX_PREFERENCE_CHARS
    over = client.post("/memory", json={"content": "x" * (memory.MAX_PREFERENCE_CHARS + 1)})
    assert over.status_code == 422
    assert str(memory.MAX_PREFERENCE_CHARS) in over.json()["detail"]
    ok = client.post("/memory", json={"content": "x" * memory.MAX_PREFERENCE_CHARS})
    assert ok.status_code == 201


def test_an_up_to_field_is_named_by_its_label_not_its_code_name():
    assert validation_copy.sentence("float_parsing", "up_to") == "Check the turn to stop at and try again."
    assert "up to" not in validation_copy.sentence("float_parsing", "body.up_to")


def test_tag_rename_and_merge_name_the_field_in_the_empty_copy_478(client):
    renamed = client.post("/tags/rename", json={"old": "a", "new": ""})
    assert renamed.status_code == 422
    assert "new tag name" in str(renamed.json()), renamed.text
    assert "The new can't" not in renamed.text
    merged = client.post("/tags/merge", json={"names": ["a"], "into": ""})
    assert "tag name to merge into" in merged.text, merged.text


def test_a_fault_inside_a_list_item_names_the_list_l_chat_786():
    from tessellate.core import validation_copy

    said, fields = validation_copy.describe([{"loc": ("body", "history", 0, "question"), "type": "missing"}])
    assert said == "In history, item 1: the question is missing."
    assert fields[0]["field"] == "history.0.question"


def test_a_category_merge_names_a_category_not_a_tag_l_general_1121(client):
    merged = client.post("/categories/1/merge", json={"into": "x"})
    assert merged.status_code == 422
    assert "category to merge into" in merged.text and "tag name" not in merged.text, merged.text


def test_a_nul_in_a_category_name_or_an_imported_file_is_refused_l_general_1120(client):
    made = client.post("/categories", json={"name": "a\x00b"})
    assert made.status_code == 422 and "hidden character" in made.text, made.text
    files = [("files", ("n.md", "hello\x00world".encode(), "text/markdown"))]
    got = client.post("/import/markdown", files=files)
    assert got.json()["imported"] == 0 and got.json()["skipped"], got.text
