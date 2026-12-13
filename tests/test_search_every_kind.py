"""Search finds every kind of thing in the notebook (L-general-177, 178, 179).

Owner, 2026-12-07: "the items that show from search results need to be better and improved and I
should be able to search for and find other objects like boards, maps, diagrams, files, images and
more. not just notes", then "also what about finding not just images but files and documents and,
graph views, and recordings and more??"

The inventory (every stored object kind and who finds it). `S` is GET /search, `F` Find anything
(search.js), `P` the command palette (app-palette.js), `L` the Library box (GET /library?q=).
BEFORE is the measured state at fb9a17941, AFTER the state this commit leaves; the numbers are
what `test_surface_coverage_numbers` pins.

    kind            stored as                          S before/after   F  P  L   note
    note            entries                            yes / yes        y  y  y   meetings are notes tagged meeting
    board           entries is_board + text objects    yes / yes        y  n  y
    mind map        entries board type map + topics    yes / yes        y  n  y
    diagram         documents file_type mmd            doc / diagram    y  n  y   own kind and glyph now
    document        documents (md, txt, data)          yes / yes        y  n  y
    code file       documents of the Code group        doc / code       y  n  y   own kind and glyph now
    code snippet    board_library_items kind snippet   no  / code       y  n  n   the editor's own library lists it
    file            attachments, media (not images)    yes / yes        y  n  y   the type word is a PDF, Spreadsheet
    image           attachments, media images          file / image     y  n  y   caption and OCR text, a thumbnail
    recording       recordings (transcript, marks)     yes / yes        y  n  y   voice notes are recordings
    bookmark        bookmarks                          yes / yes        y  n  y
    reminder        reminders                          yes / yes        y  n  n   Reminders tab only
    chat            conversations, ask_turns           yes / yes        y  n  y
    goal, list      goals + goal_items                 no  / goal       y  n  n   Goals tab only
    quiz, deck      documents marked by study_sets     doc / doc        y  n  y   found as documents
    space           spaces                             no  / no         n  y  n   the palette lists spaces as Switch rows
    saved search    preferences JSON                   no  / no         n  n  n   a stored query, not an object (L-general-182)
    template        preferences JSON                   no  / no         n  n  n   the same
    saved graph     none stored (a view is derived)    -                -  -  -   nothing to find

The fixture seeds one of each stored kind with a title word and a content word of its own; one
test per kind per surface then asks for it by each word.
"""

from __future__ import annotations

import json
import re

import pytest

from tests._app_js import frontend_text
from tests._clock import SUITE_NOW, pin_clock

#: kind -> (title word, content word, the kind GET /search must say). Made-up words, so no stemmer
#: or typo fold can reach another kind's row.
WORDS = {
    "note": ("zorbnote", "quillfernnote", "note"),
    "board": ("zorbboard", "quillfernboard", "board"),
    "map": ("zorbmap", "quillfernmap", "map"),
    "diagram": ("zorbdiagram", "quillferndiagram", "diagram"),
    "document": ("zorbdocument", "quillferndocument", "document"),
    "code": ("zorbcode", "quillferncode", "code"),
    "snippet": ("zorbsnippet", "quillfernsnippet", "code"),
    "file": ("zorbfile", "quillfernfile", "file"),
    "image": ("zorbimage", "quillfernimage", "image"),
    "upload": ("zorbupload", "quillfernupload", "image"),
    "recording": ("zorbrecording", "quillfernrecording", "recording"),
    "bookmark": ("zorbbookmark", "quillfernbookmark", "bookmark"),
    "reminder": ("zorbreminder", "quillfernreminder", "reminder"),
    "chat": ("zorbchat", "quillfernchat", "chat"),
    "goal": ("zorbgoal", "quillferngoal", "goal"),
}

#: The kinds the Library box lists (the Library is where things you made live; a reminder and a
#: goal have their own tabs and their own lists).
LIBRARY_KINDS = ("note", "board", "map", "diagram", "document", "code", "file", "image", "upload", "recording", "bookmark", "chat")


@pytest.fixture()
def notebook(session, monkeypatch):
    """One of every stored kind, in the default space, written through the ORM so the index hook runs."""
    pin_clock(monkeypatch, SUITE_NOW)
    from tessellate.core.database import (
        Attachment,
        BoardLibraryItem,
        Bookmark,
        Conversation,
        Document,
        Entry,
        Goal,
        GoalItem,
        MediaUpload,
        Recording,
        Reminder,
        WhiteboardObject,
    )
    from tessellate.core.database_base import utcnow
    from tessellate.core.database import BoardLibrary

    def words(kind: str) -> tuple[str, str]:
        return WORDS[kind][0], WORDS[kind][1]

    ids: dict[str, int] = {}
    title, body = words("note")
    note = Entry(content=f"# {title}\nthe {body} paragraph", tags="[]")
    session.add(note)
    title, body = words("board")
    board = Entry(content=f"# {title}", is_board=True, board_settings="{}", tags="[]")
    session.add(board)
    title, body = words("map")
    mind = Entry(content=f"# {title}", is_board=True, board_settings=json.dumps({"type": "map"}), tags="[]")
    session.add(mind)
    session.flush()
    session.add(WhiteboardObject(board_id=board.id, kind="text", data=json.dumps({"content": words("board")[1]})))
    session.add(WhiteboardObject(board_id=mind.id, kind="topic", data=json.dumps({"content": words("map")[1]})))
    ids.update(note=note.id, board=board.id, map=mind.id)

    for kind, file_type in (("diagram", "mmd"), ("document", "md"), ("code", "py")):
        title, body = words(kind)
        doc = Document(title=title, content=body, file_type=file_type)
        session.add(doc)
        session.flush()
        ids[kind] = doc.id

    library = BoardLibrary(name="Yours")
    session.add(library)
    session.flush()
    title, body = words("snippet")
    snippet = BoardLibraryItem(library_id=library.id, kind="snippet", name=title, payload={"language": "py", "code": body}, tags=[])
    session.add(snippet)
    session.flush()
    ids["snippet"] = snippet.id

    title, body = words("file")
    sheet = Attachment(
        entry_id=note.id,
        filename=f"{title}.xlsx",
        stored_name="file-1.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        size=2048,
        ocr_text=body,
    )
    title, body = words("image")
    picture = Attachment(
        entry_id=note.id, filename=f"{title}.png", stored_name="image-1.png", mime="image/png", size=1024, caption=f"a {body} on a bench", ocr_text="BUNNINGS receipt"
    )
    session.add_all([sheet, picture])
    title, body = words("upload")
    upload = MediaUpload(filename="up-1.jpg", original_name=f"{title}.jpg", caption=body, ocr_text="")
    session.add(upload)
    session.flush()
    ids.update(file=sheet.id, image=picture.id, upload=upload.id)

    title, body = words("recording")
    recording = Recording(title=title, state="saved", segments=json.dumps([{"start": 0, "end": 1, "text": f"we said {body} aloud"}]))
    session.add(recording)
    title, body = words("bookmark")
    mark = Bookmark(url=f"https://example.test/{title}", title=title, note=body)
    session.add(mark)
    title, body = words("reminder")
    reminder = Reminder(text=f"{title} {body}", due_at=utcnow())
    session.add(reminder)
    title, body = words("chat")
    chat = Conversation(title=title, messages=json.dumps([{"role": "user", "content": f"about {body}"}]))
    session.add(chat)
    title, body = words("goal")
    goal = Goal(title=title)
    session.add(goal)
    session.flush()
    session.add(GoalItem(goal_id=goal.id, text=f"do the {body}"))
    session.flush()
    ids.update(recording=recording.id, bookmark=mark.id, reminder=reminder.id, chat=chat.id, goal=goal.id)
    session.commit()
    return ids


def _kinds(client, query: str, **params) -> dict[tuple[str, int], dict]:
    got = client.get("/search", params={"q": query, "limit": 50, **params}).json()
    return {(hit["kind"], hit["id"]): hit for hit in got["hits"]}


# --- GET /search: every kind, by title and by content --------------------------------------------


@pytest.mark.parametrize("kind", sorted(WORDS))
@pytest.mark.parametrize("which", [0, 1], ids=["by title", "by content"])
def test_search_route_finds_each_kind(client, notebook, kind, which) -> None:
    word = WORDS[kind][which]
    found = _kinds(client, word)
    assert (WORDS[kind][2], notebook[kind]) in found, f"{kind} not found by {word}: {sorted(found)}"


def test_every_index_kind_has_a_source_and_a_finder_chip() -> None:
    from tessellate.search import index

    chips = set(re.findall(r'\{ key: "(\w+)", icon: "ph:', frontend_text("search.js")))
    for kind in index.KINDS:
        assert index.sources_for_kind(kind), f"no source writes {kind}"
        assert kind in chips, f"Find anything has no chip for {kind}"


# --- Find anything (search.js): the kind icon, the chip, an opener -------------------------------


@pytest.mark.parametrize("kind", ["note", "document", "board", "map", "file", "image", "diagram", "code", "bookmark", "reminder", "chat", "recording", "goal"])
def test_finder_draws_and_opens_each_kind(kind) -> None:
    js = frontend_text("search.js")
    assert re.search(r'\{ key: "%s", icon: "ph:[\w-]+"' % kind, js), f"{kind} has no icon row"
    opener = js.split("const FINDER_OPEN = {")[1].split("\n};")[0]
    assert re.search(r"^\s+%s: " % kind, opener, re.M), f"{kind} has no opener"


# --- the command palette (app-palette.js): not notes only ----------------------------------------


def test_palette_asks_every_kind_not_notes_only() -> None:
    js = frontend_text("app-palette.js")
    assert "&kind=note" not in js, "the palette still asks the route for notes only"
    assert "paletteObjectRows" in js
    js = frontend_text("palette-objects.js")
    for kind in ("board", "map", "diagram", "document", "code", "file", "image", "recording", "bookmark", "reminder", "goal", "chat"):
        assert f"{kind}:" in js.split("const PALETTE_OPEN = {")[1].split("\n  };")[0], f"{kind} has no palette opener"


# --- the Library box (GET /library?q=) ------------------------------------------------------------


@pytest.mark.parametrize("kind", LIBRARY_KINDS)
@pytest.mark.parametrize("which", [0, 1], ids=["by title", "by content"])
def test_library_box_finds_each_kind(client, notebook, kind, which) -> None:
    word = WORDS[kind][which]
    items = client.get("/library", params={"q": word}).json()["items"]
    want = {"upload": "image", "code": "document", "bookmark": "link"}.get(kind, kind)
    kinds = {(item["kind"], item["id"]) for item in items}
    assert (want, notebook[kind]) in kinds, f"{kind} not in the Library for {word}: {sorted(kinds)}"


def test_library_q_is_not_ignored_for_files_images_and_tags(client, notebook) -> None:
    nothing = client.get("/library", params={"q": "zzzznothing"}).json()["items"]
    assert [item for item in nothing if item["kind"] in {"file", "image", "recording", "link", "tag"}] == []


# --- the row: its own words, a location, why it matched, a thumbnail (L-general-178, 179) ----------


def test_an_image_is_an_image_with_a_thumbnail_and_its_caption_as_the_reason(client, notebook) -> None:
    hit = _kinds(client, WORDS["image"][1])[("image", notebook["image"])]
    assert hit["type"] == "Image"
    assert hit["thumb"] == f"/files/{notebook['image']}"
    assert WORDS["image"][1] in hit["snippet"]
    assert hit["where"].startswith("On the note")
    ocr = _kinds(client, "BUNNINGS")[("image", notebook["image"])]
    assert "BUNNINGS" in ocr["snippet"]


def test_a_file_says_its_type_in_a_word_and_its_own_text(client, notebook) -> None:
    hit = _kinds(client, WORDS["file"][1])[("file", notebook["file"])]
    assert hit["type"] == "Spreadsheet"
    assert WORDS["file"][1] in hit["snippet"]
    assert hit["where"].startswith("On the note")
    assert "thumb" not in hit or not hit["thumb"]


def test_a_board_shows_the_words_on_it_and_where_it_lives(client, notebook) -> None:
    hit = _kinds(client, WORDS["board"][1])[("board", notebook["board"])]
    assert WORDS["board"][1] in hit["snippet"]
    assert hit["where"] == "In the default space" or hit["where"].startswith("In ")


def test_a_board_ranks_above_nothing_it_owns(client, notebook) -> None:
    got = client.get("/search", params={"q": WORDS["board"][0]}).json()["hits"]
    assert got[0]["kind"] == "board"


def test_no_corrected_when_nothing_was_corrected(client, notebook) -> None:
    got = client.get("/search", params={"q": "zorbnote quillfernnote"}).json()
    assert got["corrected"] == ""


def test_a_code_file_says_its_language(client, notebook) -> None:
    hit = _kinds(client, WORDS["code"][1])[("code", notebook["code"])]
    assert hit["type"] == "Python"


# --- the numbers (kinds found per surface, out of the total) ---------------------------------------


def test_surface_coverage_numbers(client, notebook) -> None:
    """Before (fb9a17941): GET /search found 12 of 15 seeded kinds under their own name (a picture
    came back as a file, a diagram and a code file as documents, a snippet and a goal not at all),
    the palette 1 of 15 (notes), the Library box 6 of 12. After: all 15, 15, 12."""
    route = sum((WORDS[kind][2], notebook[kind]) in _kinds(client, WORDS[kind][1]) for kind in WORDS)
    assert route == len(WORDS)
    library = 0
    for kind in LIBRARY_KINDS:
        want = {"upload": "image", "code": "document", "bookmark": "link"}.get(kind, kind)
        items = client.get("/library", params={"q": WORDS[kind][1]}).json()["items"]
        library += (want, notebook[kind]) in {(item["kind"], item["id"]) for item in items}
    assert library == len(LIBRARY_KINDS)
