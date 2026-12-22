"""Source text: the drawing half reads the script's own constants, which no request returns; the rest asks the app.

The Library's document and board cards carry a preview of the real thing.

Both sub-tabs were reported as "boring and should probably have previews".
Each showed the same three facts for every row, an icon, a name, and a count
or a date: none of which tells four similarly-named drafts apart, or two
boards you drew last week, which is the job a list of them has.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from tessellate.api.routes_documents import PREVIEW_CHARS, _preview
from tessellate.api.routes_whiteboard import PREVIEW_POINTS, _preview_items
from tessellate.core import vault


@pytest.fixture
def open_vault(session):
    """Privacy needs a vault: without one `POST /entries/{id}/privacy`
    answers 409, not 200."""
    vault.close()
    vault.create(session, "test-passphrase")
    session.commit()
    yield
    vault.close()


def test_preview_strips_markdown_structure():
    """A preview that opens with `# ` or `- ` spends its first characters on
    syntax, and a heading is usually a restatement of the title already on the
    card."""
    text = _preview("# Chapter 3\n\n- draft\n\nThe measurement problem is real.")
    assert text.startswith("Chapter 3 · draft · The measurement")
    assert "#" not in text
    assert "- " not in text


def test_preview_keeps_its_blocks_apart():
    """INBOX 464: flattened, a heading and the list under it read as one
    run-on sentence ("Goals Ship the notebook redesign Cut travel spend by
    15% Risks The hiring freeze..."). A block that ends without a stop gets
    the app's dot separator; one that ends a sentence needs none; a
    paragraph hard-wrapped over lines stays one sentence."""
    doc = (
        "# Quarterly plan\n\n## Goals\n\n- Ship the notebook redesign\n"
        "- Cut travel spend by 15%\n\n## Risks\n\nThe hiring freeze may slow\n"
        "the second half. It may not.\n\nNext steps follow."
    )
    assert _preview(doc) == (
        "Quarterly plan · Goals · Ship the notebook redesign · Cut travel spend by 15% · "
        "Risks · The hiring freeze may slow the second half. It may not. Next steps follow."
    )


def test_a_note_preview_keeps_its_list_apart_too():
    from tessellate.api.routes_library import _clip

    assert _clip("Groceries:\n- oat milk\n- eggs\n- spinach") == "Groceries: oat milk · eggs · spinach"
    assert _clip("One line, as most notes are.") == "One line, as most notes are."
    assert _clip("A **bold** start\n\nand a second paragraph") == "A bold start · and a second paragraph"


def test_preview_cuts_at_a_word_boundary():
    """A hard slice ended the first rendered preview on "a different kind of
    de", which reads as broken rather than as truncated."""
    text = _preview("word " * 200)
    assert len(text) <= PREVIEW_CHARS + 1  # + the ellipsis
    assert text.endswith("…")
    assert not text.rstrip("…").endswith("wor")


def test_short_document_is_not_ellipsised():
    assert _preview("Just a line.") == "Just a line."


def test_preview_of_an_empty_document_is_empty():
    assert _preview("") == ""
    assert _preview("\n\n   \n") == ""


def _cards(places, w=100.0, h=60.0):
    return [(float(x), float(y), "card", "", None, w, h, None) for x, y in places]


def test_every_item_stands_whole_inside_the_picture():
    """The frame runs edge to edge, sizes included (2026-12-22). It was the span between top-left corners, so the
    furthest card began on the picture's edge: three equal cards in a row drew as two cards and a sliver."""
    items = _preview_items(_cards([(0, 0), (300, 0), (600, 400)], w=250.0, h=150.0))
    assert len({(i["w"], i["h"]) for i in items}) == 1
    assert items[0]["x"] == 0 and items[0]["y"] == 0
    assert all(i["x"] + i["w"] <= 1.0002 and i["y"] + i["h"] <= 1.0002 for i in items)
    assert items[2]["x"] + items[2]["w"] > 0.999 and items[2]["y"] + items[2]["h"] > 0.999


def test_a_lone_card_keeps_its_size_in_the_middle_of_a_board():
    """One card has no span. It is drawn on a board's worth of paper, not blown up to fill it."""
    (item,) = _preview_items(_cards([(5, 5)]))
    assert item["w"] < 0.2 and item["h"] < 0.2
    assert abs(item["x"] + item["w"] / 2 - 0.5) < 0.001 and abs(item["y"] + item["h"] / 2 - 0.5) < 0.001


def test_a_large_board_is_sampled_across_its_whole_width_not_truncated():
    """`rows[:40]` of a 300-card board is whichever 40 cards were inserted
    first, which is not the board's shape."""
    items = _preview_items(_cards([(i * 10, 0) for i in range(300)]))
    assert len(items) <= PREVIEW_POINTS
    # The last sampled item must come from near the far end of the board.
    assert items[-1]["x"] > 0.9


def test_empty_board_has_no_items():
    assert _preview_items([]) == []


def test_a_stickys_paper_and_a_boxs_fill_reach_the_thumbnail(client):
    """Every card and box drew in the app's accent, so a yellow sticky previewed blue."""
    board = client.post("/whiteboard/boards", json={"name": "Papers"}).json()
    for i, data in enumerate(({"content": "a", "sticky": True}, {"content": "b", "bg": "#ffc9de"}, {"content": "c"})):
        client.post("/whiteboard/objects", json={"kind": "text", "board_id": board["id"], "x": i * 300, "y": 0, "data": data})
    row = next(b for b in client.get("/whiteboard/boards").json() if b["id"] == board["id"])
    assert {i["label"]: i.get("color") for i in row["preview_items"]} == {"a": "#fff4a3", "b": "#ffc9de", "c": None}
    papers = (Path(__file__).parents[1] / "frontend/js/whiteboard-textedit.js").read_text()
    assert re.search(r'WB_STICKY_PAPERS = \[\s*\{ value: "#fff4a3"', papers)


# --- what the thumbnail actually says --------------------------------------
#
# Reported a second time, after the first version shipped: "the whiteboard
# preview is poor". Looking at it explained why in one glance, every card
# drew as an identical blank rectangle, so three boards all named "Cloud
# computing" showed three indistinguishable arrangements of grey blobs, and a
# board holding only sketches previewed as an *empty box* beside a line
# reading "2 sketches". A preview that carries only "how many, and roughly
# where" cannot do the job the list needs it for.


def test_a_card_carries_its_own_first_words(client):
    board = client.post("/whiteboard/boards", json={"name": "Reading"}).json()
    entry = client.post("/entries", json={"content": "# Kolmogorov complexity"}).json()
    client.post(
        "/whiteboard/nodes",
        json={"board_id": board["id"], "entry_id": entry["id"], "x": 10.0, "y": 20.0},
    )

    row = next(b for b in client.get("/whiteboard/boards").json() if b["id"] == board["id"])
    assert [i["label"] for i in row["preview_items"]] == ["Kolmogorov complexity"]
    assert [i["kind"] for i in row["preview_items"]] == ["card"]


def test_a_sketch_only_board_still_has_a_picture(client):
    """The case that previewed as nothing at all."""
    board = client.post("/whiteboard/boards", json={"name": "Doodles"}).json()
    client.post(
        "/whiteboard/sketches",
        json={"board_id": board["id"], "data": "[]", "x": 5.0, "y": 5.0},
    )

    row = next(b for b in client.get("/whiteboard/boards").json() if b["id"] == board["id"])
    assert [i["kind"] for i in row["preview_items"]] == ["sketch"]


def test_a_private_card_contributes_its_position_and_not_its_words(client, open_vault):
    """Same rule as the Connections block and the Library's file-usage chips:
    the fact of the thing is not secret, its contents are. A thumbnail is
    rendered on a wall of cards, which is the last place a private note's
    first line should appear."""
    board = client.post("/whiteboard/boards", json={"name": "Private"}).json()
    entry = client.post("/entries", json={"content": "SECRET diary line"}).json()
    client.post(
        "/whiteboard/nodes",
        json={"board_id": board["id"], "entry_id": entry["id"], "x": 1.0, "y": 2.0},
    )
    assert client.post(f"/entries/{entry['id']}/privacy", json={"private": True}).status_code == 200

    row = next(b for b in client.get("/whiteboard/boards").json() if b["id"] == board["id"])
    assert len(row["preview_items"]) == 1
    assert row["preview_items"][0]["label"] == ""
    assert "SECRET" not in str(row["preview_items"])


def test_labels_stay_with_their_own_positions(client):
    """The obvious way to break this while every number still looks
    plausible: sample the positions and the labels separately, and hand back
    a board whose cards all say the wrong thing. One stride, applied once."""
    from tessellate.api.routes_whiteboard import _preview_items

    #: Eight fields per row: x, y, kind, label, colour, width, height since the
    #: preview started carrying each item's own size (INBOX 68), and the drawn
    #: shape a sketch was made with since it started drawing each stroke as
    #: itself (INBOX 164). This test kept passing five and went red the moment a
    #: gate ran it, which is the whole reason a call that unpacks a fixed-width
    #: row belongs in a test at all.
    items = _preview_items(
        [
            (0.0, 0.0, "card", "left", None, 100.0, 60.0, None),
            (10.0, 0.0, "card", "right", None, 100.0, 60.0, None),
        ]
    )
    assert items[0]["label"] == "left"
    assert items[1]["x"] > items[0]["x"] and items[1]["label"] == "right"
