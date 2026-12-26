"""The follow-ups of every item kind in Matching records and Chat sources (LEDGER L-chat-664 to 668,
L-general-551): saved chats, spaces, saved searches and templates listed, stored items found by meaning,
an empty board named, a document never grouped as a note, and a file or image opened by its own table.

The owner, 2026-12-13: "documents and graphs and all items should appear in the matching records in the
ask tab and also as sources in the chat if they are relevant or are a match, not just notes", and "make
sure the ai and composer can properly reference and see the new matching records". Fixed clock throughout."""

from __future__ import annotations

import datetime as dt
import json
import shutil

import pytest

from tests._app_js import frontend_text
from tests._clock import pin_clock
from tests.test_ask_owner_1213 import _ask

NOW = dt.datetime(2026, 12, 13, 10, 0)


def _rows(meta: dict) -> list[tuple]:
    return [(r.get("kind"), r["id"]) for r in meta["raw_results"]]


@pytest.fixture
def glacier(session, client, monkeypatch):
    """Two notes, two documents and an empty mind map on one subject."""
    pin_clock(monkeypatch, NOW)
    ids = {"notes": [client.post("/entries", json={"content": text}).json()["id"] for text in (
        "Glacier walk with the survey team was cold.", "The glacier survey needs new boots and a tent.")]}
    ids["docs"] = [client.post("/documents", json={"title": title, "content": body}).json()["id"] for title, body in (
        ("Glacier survey report", "The glacier survey measured the moraine retreat."),
        ("Glacier survey notes", "Survey of the glacier tongue in March."))]
    ids["map"] = client.post("/whiteboard/boards", json={"name": "Glacier survey plan", "type": "map"}).json()["id"]
    return ids


# --- L-chat-668: a document is no note of a category ----------------------------------------------


def test_a_composed_overview_never_groups_documents_as_notes_of_their_kind(glacier, client):
    """Before: "Mostly they are about Document and Uncategorised. Your Document notes go together:
    Glacier survey notes and Glacier survey report, all filed under Document." A document's
    category is its kind, not a theme the person filed notes under."""
    text = _ask(client, "glacier survey")["text"]
    assert "Document notes" not in text and "filed under Document" not in text, text
    assert "about Document" not in text, text
    #: The documents are still read and named.
    assert "Glacier survey report" in text and "Glacier survey notes" in text, text


# --- L-chat-667: an empty board or map is named ---------------------------------------------------


def test_an_empty_map_matched_by_its_title_is_named_as_empty(glacier, client):
    """Before: "glacier survey plan" answered from a document and the notes; only Matching records listed the map."""
    events = _ask(client, "glacier survey plan")
    text = events["text"]
    assert f"[**Glacier survey plan**](#/library/board/{glacier['map']}) has nothing on it yet" in text, text
    #: Asked by its name, the map leads.
    assert text.startswith("Your mind map"), text
    assert ("map", glacier["map"]) in _rows(events["meta"][-1])


def test_an_empty_map_named_once_and_after_the_answer_when_only_partly_asked(glacier, client):
    text = _ask(client, "glacier survey")["text"]
    assert text.count("nothing on it yet") == 1, text
    assert not text.startswith("Your mind map"), text


def test_an_empty_map_named_in_a_list_of_others_is_named_as_empty(glacier, client, session):
    """Measured live: "The others are Glacier survey plan and glacier-survey-photo.png." said nothing of the map."""
    from tessellate.core.database import MediaUpload

    session.add(MediaUpload(filename="glacier-survey-photo.png", original_name="glacier-survey-photo.png"))
    session.commit()
    text = _ask(client, "glacier survey")["text"]
    assert f"[**Glacier survey plan**](#/library/board/{glacier['map']}) (a mind map with nothing on it yet)" in text, text
    assert text.count("nothing on it yet") == 1, text


# --- L-general-551: a file or picture opens by its own table -----------------------------------------


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
@pytest.mark.parametrize(("kind", "source", "address"), [
    ("file", "attachments", "#/library/file/1"),
    ("image", "attachment_images", "#/library/file/1"),
    ("image", "media_images", "#/library/image/1"),
    ("file", "media", "#/library/image/1"),
    ("recording", "recordings", "#/library/recording/1"),
])
def test_an_attachment_and_an_upload_with_one_id_have_two_addresses(kind, source, address):
    """Before: Find anything and Matching records opened `flashLibraryItem(kind, 1)`, the first Library card of
    id 1, which an attachment and an upload can share; a cited attachment's picture linked an upload's address."""
    from tests.test_router import _run_for

    assert _run_for(f"routeHashFor({json.dumps(kind)}, 1, {json.dumps(source)})") == address


def test_find_anything_and_matching_records_open_a_file_or_picture_by_its_source():
    """Source text: the suite runs no browser (the rows were driven in the real app instead)."""
    finder, opens, cite = frontend_text("js/search.js"), frontend_text("js/things-open.js"), frontend_text("js/answer-cite.js")
    assert "openThing(hit.kind, hit.id, { ...hit," in finder and 'file: uploadAt("file")' in opens and 'image: uploadAt("image")' in opens
    assert "routeHashFor(kind, id, item.source || item.store)" in opens and "openCitationPeek.openAddress(address)" in opens
    #: Matching records hands the row's index source to the finder's opener, and a cited item's address names it too.
    assert "source: entry.kind_source" in cite and "routeHashFor(g.kind, g.note_id, g.kind_source)" in cite


# --- L-chat-664: a saved chat or Ask turn that matches is listed ----------------------------------------


def _turn(client, question: str, history: list[dict] | None = None) -> dict:
    """An Ask box turn, with the earlier turns of its chat when it continues one."""
    events: dict[str, list] = {}
    with client.stream("POST", "/chat/stream", json={"question": question, "history": history or [], "notes_only": True}) as response:
        for line in response.iter_lines():
            if line.strip():
                event = json.loads(line)
                events.setdefault(event["type"], []).append(event)
    events["text"] = "".join(e.get("delta", "") for e in events.get("answer", []))
    return events


def _chats(meta: dict) -> list[tuple]:
    return [(r.get("kind_source"), r["id"]) for r in meta["raw_results"] if r.get("kind") == "chat"]


@pytest.fixture
def chatted(glacier, client):
    """An Ask turn about the survey, and a saved chat that talked about the moraine."""
    _ask(client, "glacier survey")
    turn = client.get("/ask-history?limit=1").json()["turns"][0]["id"]
    conv = client.post("/conversations", json={"question": "Where did I put the field kit list?",
                                                "answer": "In the glacier survey chat: the moraine retreat team packs it."}).json()["id"]
    return turn, conv


def test_a_saved_chat_or_ask_turn_whose_words_hold_the_question_is_listed_not_read(chatted, client):
    """Before: chat_items.LISTED_KINDS left chats out, so a past answer on the subject was never a record."""
    turn, conv = chatted
    events = _ask(client, "moraine retreat")
    assert sorted(_chats(events["meta"][-1])) == [("ask_turns", turn), ("conversations", conv)], _rows(events["meta"][-1])
    row = next(r for r in events["meta"][-1]["raw_results"] if r.get("kind") == "chat")
    assert row["category"] == "Chat" and row["title"], row
    #: Listed, never a source the answer quotes: its answer was made from these notes.
    assert "packs it" not in events["text"], events["text"]


def test_the_question_asked_again_never_lists_its_own_earlier_turn(chatted, client):
    turn, conv = chatted
    chats = _chats(_ask(client, "glacier survey")["meta"][-1])
    assert ("ask_turns", turn) not in chats and ("conversations", conv) in chats, chats


def test_a_chat_never_lists_itself_as_a_match(chatted, client):
    _turn_id, conv = chatted
    history = [{"question": "Where did I put the field kit list?", "answer": "In the glacier survey chat: the moraine retreat team packs it."}]
    chats = _chats(_turn(client, "moraine retreat", history)["meta"][-1])
    assert ("conversations", conv) not in chats, chats


# --- L-chat-665: a space, saved search or template that matches is listed --------------------------------


@pytest.fixture
def named_extras(glacier, client):
    """A space, a saved search and a template named for the survey, and one named for nothing asked."""
    from tessellate.core import deps

    space = client.post("/spaces", json={"name": "Moraine fieldwork"}).json()["id"]
    config = deps.get_config()
    config.set_preference("saved_finds", [{"name": "Moraine finds", "query": "moraine tag:field"}])
    config.set_preference("custom_templates", [{"name": "Moraine depth sheet", "content": "# Moraine depth sheet\nDate and depth", "description": ""},
                                               {"name": "Packing list", "content": "# Packing list", "description": ""}])
    return space


def _extras(meta: dict) -> dict:
    return {r["kind"]: r for r in meta["raw_results"] if r.get("kind") in ("space", "view", "template")}


def test_a_space_saved_search_or_template_whose_name_holds_the_question_is_listed(named_extras, client):
    """Before: Find anything showed them (`search/extras.py`), Matching records never did."""
    found = _extras(_ask(client, "moraine")["meta"][-1])
    assert set(found) <= {"space", "view", "template"} and len(found) == 2, found
    for row in found.values():
        assert row["kind_ref"] and isinstance(row["id"], int) and row["title"].startswith("Moraine"), row
        assert row["category"] in ("Space", "Saved search", "Template"), row
    if "space" in found:
        assert found["space"]["kind_ref"] == named_extras, found["space"]


def test_a_listed_extra_reads_the_same_when_the_turn_is_opened_again(named_extras, client):
    live = _extras(_ask(client, "moraine depth")["meta"][-1])
    assert set(live) == {"template"} and live["template"]["kind_ref"] == "Moraine depth sheet", live
    turn = client.get("/ask-history?limit=1").json()["turns"][0]["id"]
    again = _extras(client.get(f"/ask-history/{turn}").json())
    assert again["template"]["kind_ref"] == "Moraine depth sheet" and again["template"]["id"] == live["template"]["id"], again


def test_matching_records_open_an_extra_by_its_own_text_id():
    """The row's `id` is a number made from the name; the opener needs the space id or the name."""
    text = frontend_text("js/answer-cite.js")
    assert "openThing(entry.kind, entry.kind_ref ?? entry.id," in text and "snippet: entry.content" in text


# --- L-chat-666: a stored item matches by meaning when the search model is on ---------------------------


@pytest.fixture
def carnival(session, client, monkeypatch):
    """A note, a picture captioned for a sprint carnival, a goal and a shopping bookmark (`tests/fakes.py`
    reads athletics, sprint and carnival as one topic, shopping and milk as another)."""
    from tessellate.core.database import Bookmark, Goal, MediaUpload

    pin_clock(monkeypatch, NOW)
    client.post("/entries", json={"content": "Glacier walk with the survey team was cold."})
    items = {"image": MediaUpload(filename="c-01.png", original_name="c.png", caption="Sprint carnival photo"),
             "goal": Goal(title="Finish the glacier survey"),
             "bookmark": Bookmark(url="https://example.org/milk", title="Shopping for milk")}
    session.add_all(items.values())
    session.commit()
    return {kind: item.id for kind, item in items.items()}


def _meaning_on():
    from tessellate.core import deps
    from tests.fakes import FakeEmbeddingService

    deps.override_ai(embeddings=FakeEmbeddingService(available=True))


def _kinds(meta: dict) -> list[tuple]:
    return [(r.get("kind"), r["id"]) for r in meta["raw_results"] if r.get("kind") in ("image", "goal", "bookmark")]


def test_a_stored_item_near_the_question_in_meaning_is_listed(carnival, client):
    """Before: "athletics" listed nothing, as no word of the caption is the question's."""
    _meaning_on()
    assert _kinds(_ask(client, "athletics")["meta"][-1]) == [("image", carnival["image"])]


def test_without_the_search_model_items_match_by_words_only(carnival, client):
    assert _kinds(_ask(client, "athletics")["meta"][-1]) == []


def test_a_word_match_comes_first_and_an_unrelated_item_is_never_listed_by_meaning(carnival, client):
    _meaning_on()
    assert _kinds(_ask(client, "glacier survey")["meta"][-1]) == [("goal", carnival["goal"])]


def test_an_item_found_by_meaning_alone_is_listed_not_read(carnival, client):
    """Nearness is a weaker sign than every word: the answer never quotes such an item as a source."""
    _meaning_on()
    events = _ask(client, "athletics")
    assert "Sprint carnival photo" not in events["text"], events["text"]


def test_a_found_picture_or_file_drags_as_the_table_its_id_is_in():
    """L-general-552: an attachment and an upload can share id 1, so the drag handle follows the index source."""
    js = frontend_text("search-kinds.js")
    body = js[js.index("const DRAG_SOURCE = ") :][:600]
    assert 'attachments: "file", attachment_images: "file", media_images: "image", media: "upload"' in body
    assert "Object.hasOwn(DRAG_SOURCE, hit.source)" in body
