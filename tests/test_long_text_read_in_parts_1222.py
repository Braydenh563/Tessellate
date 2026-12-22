"""A long note or document is read a part at a time, and says which part (audit 1222 B1). Fake transport."""

from __future__ import annotations

import pytest

from tessellate.ai.tools import execute_tool

LONG = "Orchard manual\n" + "".join(f"Section {n:04d} prune the row. " for n in range(1, 800))


@pytest.fixture(params=[("get_note", "note_id"), ("get_document", "document_id")])
def long_text(request, client):
    tool, field = request.param
    if tool == "get_note":
        return tool, field, client.post("/entries", json={"content": LONG}).json()["id"], 4_000
    return tool, field, client.post("/documents", json={"title": "Orchard", "content": LONG}).json()["id"], 12_000


def test_the_first_part_says_how_much_it_is(session, long_text):
    tool, field, ident, cap = long_text
    got = execute_tool(session, tool, {field: ident})
    assert got["content"] == LONG[:cap] and got["truncated"]
    assert f"the first {cap:,} of {len(LONG):,} characters" in got["label"]
    assert "in full" not in got["label"]
    assert f"{tool}({field}={ident}, start={cap})" in got["part"]


def test_every_part_is_reachable_and_they_add_up(session, long_text):
    tool, field, ident, cap = long_text
    read, start = "", 0
    while start < len(LONG):
        got = execute_tool(session, tool, {field: ident, "start": start})
        read, start = read + got["content"], start + cap
    assert read == LONG
    assert "That is the end." in got["part"]
    assert f"of {len(LONG):,} characters" in got["label"] and "the first" not in got["label"]


@pytest.mark.parametrize("start", [-5, None, 10**9])
def test_a_wrong_start_still_reads(session, long_text, start):
    tool, field, ident, _cap = long_text
    assert execute_tool(session, tool, {field: ident, "start": start})["content"]


def test_a_short_one_is_still_read_in_full(client, session):
    note = client.post("/entries", json={"content": "Short one"}).json()["id"]
    got = execute_tool(session, "get_note", {"note_id": note})
    assert got["content"] == "Short one" and got["label"].endswith("in full") and "part" not in got


def test_a_long_file_is_read_on_from_where_it_stopped(session):
    from tessellate.core.database import MediaUpload

    row = MediaUpload(filename="scan.png", original_name="scan.png", vision_ocr_text=LONG)
    session.add(row)
    session.commit()
    first = execute_tool(session, "read_file", {"kind": "upload", "file_id": row.id})
    total = len(first["text"])
    assert "the first 2,000 of " in first["label"] and f"read_file(kind=upload, file_id={row.id}, start=2000)" in first["part"]
    second = execute_tool(session, "read_file", {"kind": "upload", "file_id": row.id, "start": total})
    assert second["text"] and LONG[: 2 * total].endswith(second["text"][-100:])
    found = execute_tool(session, "read_file", {"kind": "upload", "file_id": row.id, "query": "Section 0700"})
    assert "Section 0700" in found["text"] and found["label"].endswith("(text around your search term)")
