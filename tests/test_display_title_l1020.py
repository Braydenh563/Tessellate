"""L-general-1020: one title for a note with no heading, wherever it is listed, drawn or exported.

The file an export names, the table view's rows and the graph's node label each derived their own
(60 raw characters, 60 hard-cut, 40 with an ellipsis). They now share `manager_text.display_title`.
"""

from __future__ import annotations

import re

import pytest

from tessellate.entry import manager_text

LONG = "Remember to ring the plumber about the leak under the sink in the upstairs bathroom before Friday"


@pytest.mark.parametrize(
    ("content", "limit", "want"),
    [
        ("# Roof quote\nThree bids so far.", 60, "Roof quote"),
        (LONG, 60, "Remember to ring the plumber about the leak under the sink…"),
        (LONG, 20, "Remember to ring th…"),
        ("![pic](a.png)\n\n**Seraphine** went home", 60, "Seraphine went home"),
        ("---\ntype: Meeting\n---\nAgenda for Friday", 60, "Agenda for Friday"),
        ("", 60, "Untitled note"),
        ("![pic](a.png)", 60, "Untitled note"),
        ("short", 60, "short"),
    ],
)
def test_display_title(content, limit, want):
    assert manager_text.display_title(content, limit) == want


def test_a_note_with_no_heading_reads_the_same_in_the_graph_the_table_and_the_export(client):
    made = client.post("/entries", json={"content": LONG, "category": "Home"})
    note_id = made.json()["id"]
    want = manager_text.display_title(LONG, 60)
    graph = next(n for n in client.get("/graph").json()["nodes"] if n["id"] == note_id)
    table = client.get("/entries/query", params={"q": "plumber"}).json()
    exported = client.get(f"/entries/{note_id}/export.md")
    name = re.search(r'filename="?([^";]+)', exported.headers["content-disposition"]).group(1)
    assert graph["preview"] == manager_text.display_title(LONG, 40)
    assert want.startswith(graph["preview"].rstrip("…").rstrip())
    assert name == "Remember-to-ring-the-plumber-about-the-leak-under-the-sink.md"
    assert [r["title"] for r in table["rows"]] == [want]
