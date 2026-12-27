"""`GET /entries?preview=` (audit 1031 BK10): each row's first characters.

The Notes list asks for `preview=300` (INBOX 1525: its search is the index's,
and an open, an edit or a save fetches the whole note by id), so the default
is unchanged for every other caller; a caller that draws a row's first lines
asks for less. The tag reasons are a pure function of the text, so a list
reads each note's answer once.
"""

from __future__ import annotations

import pytest

from tessellate.ai import composer_frame
from tessellate.entry import tag_reasons

LONG = "# Plan\n\n" + " ".join(f"word{i}" for i in range(400))


def test_default_list_carries_the_whole_text(client):
    made = client.post("/entries", json={"content": LONG, "defer_filing": True}).json()
    rows = client.get("/entries?limit=5").json()
    row = next(r for r in rows if r["id"] == made["id"])
    assert row["content"] == LONG
    assert row["content_truncated"] is False


def test_preview_cuts_at_a_word_and_says_so(client):
    made = client.post("/entries", json={"content": LONG, "defer_filing": True}).json()
    row = next(r for r in client.get("/entries?limit=5&preview=120").json() if r["id"] == made["id"])
    assert row["content_truncated"] is True
    assert len(row["content"]) <= 120
    assert LONG.startswith(row["content"])
    assert not row["content"].endswith("wor")  # a word, not half of one
    assert row["title"] == "Plan"
    assert row["content_hash"] == made["content_hash"]  # the whole text's


@pytest.mark.parametrize(
    "text",
    [
        "See https://example.org/" + "a/" * 400,  # one long link after one word
        "- [ ] one\n\n```\n" + "z" * 600 + "\n```",  # a long line in a fence
    ],
)
def test_a_long_unbroken_run_is_cut_inside_it_not_dropped_whole(client, text):
    """The cut backs up to a space only to save a half word: backing up over a long link or line left a card
    holding "See", or an empty code block, with Show more under it."""
    made = client.post("/entries", json={"content": text, "defer_filing": True}).json()
    row = next(r for r in client.get("/entries?preview=300").json() if r["id"] == made["id"])
    assert row["content_truncated"] is True
    assert 200 < len(row["content"]) <= 300


def test_a_short_note_is_not_marked_truncated(client):
    made = client.post("/entries", json={"content": "short", "defer_filing": True}).json()
    row = next(r for r in client.get("/entries?preview=120").json() if r["id"] == made["id"])
    assert row["content"] == "short" and row["content_truncated"] is False


def test_preview_works_on_the_ids_read_and_is_bounded(client):
    made = client.post("/entries", json={"content": LONG, "defer_filing": True}).json()
    rows = client.get(f"/entries?ids={made['id']}&preview=50").json()
    assert rows[0]["content_truncated"] is True and len(rows[0]["content"]) <= 50
    assert client.get("/entries?preview=99999").status_code == 422
    assert client.get("/entries?preview=-1").status_code == 422


def test_a_preview_row_carries_the_numbers_of_the_whole_text(client):
    text = "# Plan\n\n- [ ] one\n- [x] two\n1. [ ] three\n\n" + " ".join(["filler"] * 300)
    made = client.post("/entries", json={"content": text, "defer_filing": True}).json()
    row = next(r for r in client.get("/entries?preview=60").json() if r["id"] == made["id"])
    assert row["content_truncated"] is True and len(row["content"]) <= 60
    #: The one word rule (L-chat-7403): not the title line, a bare mark or a ticked box.
    assert (row["word_count"], row["tasks_open"], row["tasks_done"]) == (composer_frame.note_words(text), 2, 1)
    whole = next(r for r in client.get("/entries").json() if r["id"] == made["id"])
    assert whole["word_count"] is None  # a whole row is counted by whoever holds it


def test_a_meeting_is_sent_whole_because_its_card_reads_the_sections(client):
    text = "---\ntype: meeting\n---\n# Weekly\n\n" + " ".join(["filler"] * 300) + "\n\n## Decisions\n\n- ship it"
    made = client.post("/entries", json={"content": text, "defer_filing": True}).json()
    row = next(r for r in client.get("/entries?preview=60").json() if r["id"] == made["id"])
    assert row["properties"].get("type") == ["meeting"]
    assert row["content"] == text and row["content_truncated"] is False


def test_tag_reasons_are_remembered_per_text():
    tag_reasons._cached_reasons.cache_clear()
    first = tag_reasons.reasons("I went running and squats today", ["running"])
    again = tag_reasons.reasons("I went running and squats today", ["running"])
    assert first == again
    assert tag_reasons._cached_reasons.cache_info().hits == 1
    assert tag_reasons.reasons("", ["running"]) == {}


def test_a_preview_row_counts_the_headings_of_the_whole_text_outside_code_fences(client):
    """S74: the note card Headings row needs the count of a text it holds only the start of."""
    text = "# Plan\n\n## One\n\n```\n# not a heading\n```\n\n### Two\n\n#nospace\n\n" + " ".join(["filler"] * 300)
    made = client.post("/entries", json={"content": text, "defer_filing": True}).json()
    row = next(r for r in client.get("/entries?preview=60").json() if r["id"] == made["id"])
    assert row["heading_count"] == 3
    whole = next(r for r in client.get("/entries").json() if r["id"] == made["id"])
    assert whole["heading_count"] is None


def test_a_note_a_card_can_hold_is_not_cut(client):
    """`whole_upto` (L-general-6362): a card that had room for the rest read it at once and changed height."""
    short = client.post("/entries", json={"content": "word " * 100}).json()["id"]
    long = client.post("/entries", json={"content": "word " * 400}).json()["id"]
    rows = {r["id"]: r for r in client.get("/entries?preview=300&whole_upto=1200").json()}
    assert rows[short]["content_truncated"] is False and len(rows[short]["content"]) > 300
    assert rows[long]["content_truncated"] is True and len(rows[long]["content"]) <= 300
