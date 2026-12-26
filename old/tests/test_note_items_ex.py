"""Lane EX (owner, 2026-12-13): tables, pictures, files, figures and checklists
in notes as citable items with a stable anchor, the composer's asks about
them, and the same cards for any answer's citations, model or none
(`ai/composer_items.py`; CHAT_PLAN decision 75)."""

from __future__ import annotations

import re
from datetime import datetime
from urllib.parse import urlparse

import pytest

from tessellate.ai import composer_items as ci

BUDGET = """# Budget 2026

Spending by month:

| Month | Rent | Food |
| --- | ---: | --- |
| January | 1200 | 340 |
| February | 1200 | 310 |
| March | 1250 | 365 |
| April | 1250 | 290 |

## Second table

| Item | Cost |
|---|---|
| Bike | 400 |

![receipt from the shop](/media/receipt.png)
![a remote cat](https://example.com/cat.png)
See [the contract](/files/7) and [the web](https://example.com/a.pdf).

```python
| not | a table |
| --- | --- |
```

```mermaid
flowchart LR
  A --> B
  B --> C
  C --> D
```

Packing:
- [x] Passport
- [ ] Charger
- [ ] Sun cream
"""


def test_every_kind_is_read_with_its_anchor_in_reading_order():
    items = ci.extract(BUDGET)
    assert [(i["kind"], i["anchor"]) for i in items] == [
        ("table", "table-1"), ("table", "table-2"), ("image", "image-1"), ("file", "file-1"),
        ("figure", "figure-1"), ("checklist", "checklist-1"),
    ]
    assert [i["label"] for i in items] == ["Table 1", "Table 2", "Image 1", "File 1", "Figure 1", "Checklist 1"]


def test_a_table_keeps_its_head_rows_and_caption():
    first, second = [i for i in ci.extract(BUDGET) if i["kind"] == "table"]
    assert first["title"] == "Spending by month"
    assert first["head"] == ["Month", "Rent", "Food"]
    assert first["rows"][0] == ["January", "1200", "340"]
    assert len(first["rows"]) == 4
    assert first["passage"] == "Month"
    assert second["title"] == "Second table"


def test_only_the_notebooks_own_files_are_items():
    items = ci.extract(BUDGET)
    srcs = [i.get("src") for i in items if i["kind"] in ("image", "file")]
    assert srcs == ["/media/receipt.png", "/files/7"]
    assert not any(urlparse(str(v)).hostname == "example.com" for i in items for v in i.values())


def test_a_code_block_is_not_a_table_and_a_mermaid_block_is_a_figure():
    figure = next(i for i in ci.extract(BUDGET) if i["kind"] == "figure")
    assert figure["figure_kind"] == "flowchart"
    assert figure["lines"] == ["flowchart LR", "  A --> B", "  B --> C"]


def test_a_checklist_counts_its_ticks():
    checklist = next(i for i in ci.extract(BUDGET) if i["kind"] == "checklist")
    assert checklist["title"] == "Packing"
    assert [c["done"] for c in checklist["checks"]] == [True, False, False]
    card = ci.card(checklist, 3, "Budget 2026")
    assert (card["total"], card["done"], card["note_id"], card["note"]) == (3, 1, 3, "Budget 2026")


def test_a_properties_block_is_never_an_item():
    assert ci.extract("---\nstatus: | a | b |\n---\nplain words") == []


def test_a_card_carries_three_rows_and_the_count():
    card = ci.card(ci.extract(BUDGET)[0], 1, "Budget")
    assert len(card["rows"]) == 3 and card["row_count"] == 4


def test_a_quoted_table_is_markdown_again():
    quoted = ci.quote_table(ci.extract(BUDGET)[0])
    assert quoted.splitlines()[:3] == ["| Month | Rent | Food |", "| --- | --- | --- |", "| January | 1200 | 340 |"]


def test_attachments_join_the_notes_items_once():
    class Att:
        def __init__(self, ident, name, mime):
            self.id, self.filename, self.mime = ident, name, mime

    items = ci.note_items(BUDGET, [Att(7, "contract.pdf", "application/pdf"), Att(9, "map.png", "image/png")])
    assert [(i["kind"], i.get("src"), i["anchor"]) for i in items if i["kind"] in ("image", "file")] == [
        ("image", "/media/receipt.png", "image-1"), ("file", "/files/7", "file-1"), ("image", "/files/9", "image-2"),
    ]


@pytest.mark.parametrize(("asked", "kinds"), [
    ("what does the table in my budget say", {"table"}),
    ("any pictures of the bike", {"image"}),
    ("my to-do lists", {"checklist"}),
    ("what did I spend in March", set()),
])
def test_the_kinds_a_question_names(asked, kinds):
    assert ci.asked_kinds(asked) == kinds


# The composer's asks, over a notebook -------------------------------------------------


@pytest.fixture
def notebook(tmp_path, monkeypatch):
    from tessellate.core import deps
    from tessellate.core.database import Attachment
    from tessellate.entry import manager
    from tests._clock import pin_clock
    from tests.fakes import FakeEmbeddingService, FakeOllama

    pin_clock(monkeypatch, datetime(2026, 12, 13, 10, 0))
    monkeypatch.setenv("TESSELLATE_PARSE_INLINE", "1")
    deps.reset_app_state()
    deps.init_app_state(data_dir=tmp_path / "data")
    deps.override_ai(ollama=FakeOllama(running=False), embeddings=FakeEmbeddingService(available=False))
    session = deps.get_db().session()
    ids = {
        "budget": manager.create_entry(session, BUDGET, category_name="Money").id,
        "trip": manager.create_entry(session, "# Trip to Lisbon\n\n![the old tram](/media/tram.jpg)\n\n- [ ] Book hotel\n- [x] Flights", category_name="Travel").id,
        "plain": manager.create_entry(session, "# Groceries\n\nmilk and bread", category_name="Home").id,
    }
    secret = manager.create_entry(session, "# Secret\n\n| a | b |\n|---|---|\n| 1 | 2 |", category_name="Home")
    secret.is_private = True
    session.add(Attachment(entry_id=ids["trip"], filename="tickets.pdf", stored_name="s1", mime="application/pdf", size=10))
    session.commit()
    yield session, ids
    session.close()
    deps.reset_app_state()


def _plain(text: str) -> str:
    return re.sub(r"\[\*\*(.+?)\*\*\]\([^)]*\)", r"\1", text)


def test_show_me_my_tables_names_each_with_its_note_and_draws_cards(notebook):
    session, ids = notebook
    said, cards = ci.answer(session, "show me my tables")
    assert _plain(said["delta"]) == "You have two tables in one note: Table 1 in Budget 2026 and Table 2 in Budget 2026."
    assert cards["panel"] == "items"
    assert [(c["kind"], c["note_id"], c["anchor"]) for c in cards["items"]] == [("table", ids["budget"], "table-1"), ("table", ids["budget"], "table-2")]


def test_a_private_note_is_never_read(notebook):
    session, _ = notebook
    said, cards = ci.answer(session, "what tables do I have")
    assert "Secret" not in said["delta"] and all(c["note"] != "Secret" for c in cards["items"])


def test_notes_with_images_lists_the_notes(notebook):
    session, ids = notebook
    #: Lane CF: "notes with images" is composer_holding's ask (lane NT, notes and documents alike); its words lead, this module's cards follow.
    said, _grounding, cards = ci.answer(session, "notes with images")
    assert _plain(said["delta"]) == "Two notes have a picture in them: Trip to Lisbon and Budget 2026."
    assert {c["src"] for c in cards["items"]} == {"/media/tram.jpg", "/media/receipt.png"}


def test_the_table_in_a_note_quotes_it_as_a_real_table(notebook):
    session, ids = notebook
    said, cards = ci.answer(session, "the second table in budget 2026")
    assert _plain(said["delta"]).startswith("Table 2 in Budget 2026, Second table:\n\n| Item | Cost |")
    assert [c["anchor"] for c in cards["items"]] == ["table-2"]


def test_the_checklist_in_a_note_is_quoted_with_its_ticks(notebook):
    session, _ = notebook
    said, _cards = ci.answer(session, "show me the checklist in Trip to Lisbon")
    assert said["delta"].endswith("- [ ] Book hotel\n- [x] Flights")


def test_a_note_with_none_of_the_kind_says_so(notebook):
    session, _ = notebook
    (said,) = ci.answer(session, "the table in groceries")
    assert _plain(said["delta"]) == "Groceries has no table in it."


def test_files_about_a_topic_come_from_the_notes_that_hold_them(notebook):
    session, ids = notebook
    said, cards = ci.answer(session, "what files do I have about lisbon")
    assert _plain(said["delta"]) == "You have one file about lisbon in one note: File 1 in Trip to Lisbon."
    assert cards["items"][0]["src"] == "/files/1" and cards["items"][0]["title"] == "tickets.pdf"


def test_the_library_inventory_stays_the_library_readers(notebook):
    session, _ = notebook
    assert ci.answer(session, "what files do I have") is None
    assert ci.answer(session, "what did I spend in March") is None


def test_cited_notes_give_cards_for_the_kind_asked_or_quoted(notebook):
    session, ids = notebook
    asked = ci.cited(session, [ids["budget"], ids["plain"]], "what's in my budget table", "Rent was 1200.")
    assert [c["anchor"] for c in asked["items"]] == ["table-1", "table-2"]
    quoted = ci.cited(session, [ids["budget"]], "what did I spend in March", "In March rent was 1250 and food was 365.")
    assert [c["anchor"] for c in quoted["items"]] == ["table-1"]
    assert ci.cited(session, [ids["plain"]], "what's in my groceries", "Milk and bread.") is None


# The chat stream, model off and on (decision 75) -------------------------------

def _stream(question: str) -> list[dict]:
    import json

    from fastapi.testclient import TestClient

    from tessellate.api.app import create_app

    with TestClient(create_app()).stream("POST", "/chat/stream", json={"question": question, "history": [], "use_tools": False}) as response:
        return [json.loads(line) for line in response.iter_lines() if line.strip()]


def _panels(events: list[dict]) -> list[dict]:
    return [e for e in events if e.get("type") == "panel" and e.get("panel") == "items"]


def test_the_composer_answers_with_the_same_cards_in_the_chat_stream(notebook):
    _, ids = notebook
    events = _stream("show me my tables")
    said = "".join(e.get("delta", "") for e in events if e.get("type") == "answer")
    assert "two tables" in _plain(said)
    [cards] = _panels(events)
    assert [(c["note_id"], c["anchor"]) for c in cards["items"]] == [(ids["budget"], "table-1"), (ids["budget"], "table-2")]


def test_a_model_up_gets_the_same_cards_under_its_words(notebook):
    from tessellate.core import deps
    from tests.fakes import FakeOllama

    _, ids = notebook
    model = FakeOllama(running=True)
    model.librarian_reply = "You have two tables, both in Budget 2026."
    deps.override_ai(ollama=model)
    events = _stream("show me my tables")
    [cards] = _panels(events)
    assert [(c["note_id"], c["anchor"]) for c in cards["items"]] == [(ids["budget"], "table-1"), (ids["budget"], "table-2")]


def test_a_cited_note_s_table_gets_its_card_when_the_answer_quotes_it(notebook):
    from tessellate.api import chat_extra

    session, ids = notebook
    grounding = [{"note_id": ids["budget"]}, {"note_id": ids["plain"]}]
    [cards] = chat_extra.item_cards(session, grounding, "what did I budget for rent", "In January rent was 1200 and food 340.", set())
    assert {c["note_id"] for c in cards["items"]} == {ids["budget"]}
    assert chat_extra.item_cards(session, grounding, "what did I budget", "Rent is 1200.", {"panel"}) == []


def test_a_saved_turn_keeps_its_cards_rebuilt_and_never_a_remote_address():
    from tessellate.api.conversation_drawn import panels_field

    card = ci.card(ci.extract(BUDGET)[0], 4, "Budget 2026")
    picture = {"kind": "image", "note_id": 4, "label": "Image 1", "src": "https://example.com/cat.png", "evil": "<script>"}
    [kept] = panels_field([{"type": "panel", "panel": "items", "items": [card, picture, {"kind": "video", "note_id": 4}]}])["panels"]
    assert [c["kind"] for c in kept["items"]] == ["table", "image"]
    assert kept["items"][0]["rows"] == card["rows"] and kept["items"][0]["row_count"] == 4
    assert kept["items"][1]["src"] == "" and "evil" not in kept["items"][1]


def test_a_saved_find_card_keeps_its_library_address_and_never_a_remote_one():
    from tessellate.api.conversation_drawn import panels_field

    found = {"kind": "image", "title": "receipt.jpg", "label": "Image", "src": "/media/receipt-01.jpg", "library_id": 3}
    remote = {"kind": "image", "title": "x", "label": "Image", "src": "https://example.com/x.png", "library_id": 4}
    [kept] = panels_field([{"type": "panel", "panel": "items", "items": [found, remote, {"kind": "image", "title": "none"}]}])["panels"]
    assert [(c["library_id"], c["src"]) for c in kept["items"]] == [(3, "/media/receipt-01.jpg"), (4, "")]
