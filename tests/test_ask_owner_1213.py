"""Source text: the peek and the cards are drawn in the browser, so their code is pinned beside the stream tests.

The owner's Ask reports, 2026-12-13 (model off, the composer answering).

1. "code editor" answered from two documents and offered nothing of the app's
   own: an answer to a short phrase that names one of the app's places now
   carries its link (`feature_link`, over `find_it`'s catalogue), and two
   documents are "documents", never "notes".
2. A cited document's peek said "A note", a blank body and "Open note"; its
   foot cut "edited 9 Nov" short and wrapped "Open document" onto two lines.
3. "notes with a table" hid Matching records: the app's own reader answered,
   so no search ran and nothing was listed. The notes it names are listed.
4. The note card's preview read "Item · Cost · --- · ---", and the document it
   named had no card.

Fixed clock throughout."""

from __future__ import annotations

import datetime as dt
import json
import re
import shutil
import subprocess

import pytest

from tests._app_js import app_js_text, frontend_text
from tests._clock import pin_clock

TABLE_NOTE = "Shopping budget\n\n| Item | Cost | Shop |\n| --- | --- | --- |\n| Milk | 2 | Corner |\n| Bread | 3 | Bakery |"
TABLE_DOC = "# Lecture notes\n\nWeek one.\n\n| Topic | Pages |\n| --- | --- |\n| Cells | 4 |\n"


def _ask(client, question: str) -> dict:
    """An Ask box turn (Notes, Ask: `notes_only`), its events by type."""
    events: dict[str, list] = {}
    body = {"question": question, "history": [], "notes_only": True}
    with client.stream("POST", "/chat/stream", json=body) as response:
        assert response.status_code == 200
        for line in response.iter_lines():
            if line.strip():
                event = json.loads(line)
                events.setdefault(event["type"], []).append(event)
    events["text"] = "".join(e.get("delta", "") for e in events.get("answer", []))
    return events


@pytest.fixture
def ask(session, client, monkeypatch):
    pin_clock(monkeypatch, dt.datetime(2026, 12, 13, 10, 0))
    ids = {"note": client.post("/entries", json={"content": TABLE_NOTE}).json()["id"]}
    client.post("/entries", json={"content": "Met Sam for coffee and talked about the garden."})
    ids["doc"] = client.post("/documents", json={"title": "Lecture notes", "content": TABLE_DOC}).json()["id"]
    for title, content in (("test-checklist", "Open the code editor and type a function. Switch the code editor theme."),
                           ("windows-playtest notes", "The code editor lagged on Windows when a file was long.")):
        ids[title] = client.post("/documents", json={"title": title, "content": content}).json()["id"]
    return lambda q: _ask(client, q), ids


# --- 3. the records an app-written answer names -------------------------------


def test_a_holding_answer_lists_the_notes_it_names_as_matching_records(ask):
    turn, ids = ask
    out = turn("notes with a table")
    assert out["text"].startswith("One note and one document have a table in them"), out["text"]
    meta = out["meta"][-1]
    #: And the document it names: Matching records lists every kind, not only notes (the owner, 2026-12-13,
    #: `tests/test_records_all_kinds_1213.py`); a document's row says its kind, its id being another table's.
    assert [(r.get("kind"), r["id"]) for r in meta["raw_results"]] == [(None, ids["note"]), ("document", ids["doc"])], meta["raw_results"]
    #: Not "none": that mode hides the column (`renderChatMeta`).
    assert meta["search_mode"] == "named"


def test_the_named_mode_has_words_in_both_places():
    labels = re.search(r"const SEARCH_MODE_LABELS = \{(.*?)\n\};", app_js_text(), re.S).group(1)
    assert re.search(r"\bnamed: \"[a-z][^\"]+\"", labels)
    from tessellate.ai import why

    assert why.SEARCHES.get("named")


def test_named_rows_never_list_a_private_or_deleted_note(session):
    from tessellate.api import chat_pool
    from tessellate.entry import manager

    kept = manager.create_entry(session, "Kept\n\nwords")
    hidden = manager.create_entry(session, "Hidden\n\nwords")
    hidden.is_private = True
    session.commit()
    rows = [{"note_id": kept.id}, {"note_id": hidden.id}, {"note_id": 99, "kind": "document"}, {"note_id": kept.id}]
    named = chat_pool.named_rows(session, [{"type": "answer", "delta": "x"}, {"type": "grounding", "sentences": rows}])
    assert [r.id for r in named] == [kept.id]


# --- 1. the app's own place a short phrase names --------------------------------


@pytest.mark.parametrize(("asked", "surface"), [
    ("code editor", "reveal:doc-code"),
    ("timer", "reveal:widget-focus"),
    ("sketch pad", "reveal:sketch"),
    ("tell me about the writing room", "reveal:writing-room"),
])
def test_a_short_phrase_that_names_a_place_gets_its_link(asked, surface):
    from tessellate.ai import feature_link

    offer = feature_link.offer(asked)
    assert offer is not None and offer["surface"] == surface, offer
    assert offer["kind"] == "open" and offer["label"].startswith("Show me ")


@pytest.mark.parametrize("asked", ["notes with a table", "lecture notes", "shopping budget", "notes",
                                   "what did I say about the code editor last week and why", "is it the timer"])
def test_anything_else_gets_none(asked):
    from tessellate.ai import feature_link

    assert feature_link.offer(asked) is None


def test_the_code_editor_answer_keeps_its_documents_and_adds_the_link(ask):
    turn, ids = ask
    out = turn("code editor")
    said = out["text"]
    assert "test-checklist" in said and "windows-playtest notes" in said, said
    assert said.rstrip().endswith("Show me Code editor"), said
    offers = [e["offer"] for e in out.get("offer", [])]
    assert any(o.get("surface") == "reveal:doc-code" for o in offers), offers


def test_documents_are_counted_as_documents(ask):
    turn, _ = ask
    said = turn("tell me about code editor")["text"]
    assert "notes of yours" not in said and "of your notes" not in said, said
    assert re.search(r"\bdocuments\b", said), said


def test_the_code_editor_is_a_catalogue_row_with_a_landing():
    features = frontend_text("js/app-features.js")
    assert re.search(r'name: "Code editor", desc: "[^"]+", reveal: "doc-code"', features)
    targets = frontend_text("js/reveal-targets.js")
    assert re.search(r'"doc-code": \{[^\n]*LIBRARY_CREATE_BY_KIND\.code\.run\(\)', targets)


def test_the_guide_topic_answers_code_editor():
    from tessellate.ai import help_chat

    assert help_chat.topics_for("code editor")[0]["id"] == "code-files"


# --- 2. a cited document's peek --------------------------------------------------


def test_a_cited_document_is_read_by_its_address():
    cite = frontend_text("js/answer-cite.js")
    #: `citedAddress` gives every kind its address since L-chat-666; a document's is still `#/docs/<id>`.
    assert "address: citedAddress(g)" in cite
    assert 'if (["document", "diagram", "code"].includes(g.kind)) return `#/docs/${g.note_id}`;' in cite
    peek = frontend_text("js/citation-peek.js")
    #: Read once, then the peek opens with the document's title, words and door.
    assert re.search(r"if \(source\.address && !source\.what\) return void kindPeekSource\(source\.address", peek)


def test_the_peek_foot_never_cuts_its_facts_or_wraps_its_button():
    css = frontend_text("css/02-chat-graph.css")
    foot = re.search(r"\.citation-peek-foot button \{(.*?)\}", css, re.S)
    assert foot and "white-space: nowrap" in foot.group(1) and "flex: none" in foot.group(1)
    meta = re.search(r"\.citation-peek-meta \{(.*?)\}", css, re.S)
    assert meta and "white-space: normal" in meta.group(1), "the facts wrap rather than lose “edited 9 Nov”"


# --- 4. the cards under an answer -------------------------------------------------


def _grab(source: str, pattern: str) -> str:
    match = re.search(pattern, source, re.S | re.M)
    assert match, pattern
    return match.group(0)


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_a_table_preview_drops_its_rule_row():
    source = app_js_text()
    parts = [_grab(source, rf"^function {name}\(.*?^\}}\n") for name in
             ("stripFrontmatter", "stripBlockIds", "previewBlocks", "stripMarkdownPreview", "flattenNoteMarkdown", "plainText")]
    parts.append(_grab(source, r"^const wikiLinks = \{.*?^\};\n"))
    script = "\n".join(parts) + f"\nprocess.stdout.write(JSON.stringify(plainText({json.dumps(TABLE_NOTE)})));"
    said = json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout)
    assert "---" not in said and "|" not in said, said
    assert "Item · Cost · Shop" in said and "Milk · 2 · Corner" in said, said


def test_a_document_an_answer_names_gets_its_card():
    kit, items = frontend_text("js/reply-kit.js"), frontend_text("js/reply-items.js")
    assert "Kit.replyDocId(link)" in kit and "Kit.replyDocCard(id," in kit
    assert re.search(r"function replyDocId\(link\)", items)
    assert "Kit.replyCard({" in items and "openDocumentFromNote(id)" in items
    #: The heading counts what is there, never "The note" over a document.
    assert re.search(r"function replyCardsHead\(notes, docs\)", items) and "Kit.replyCardsHead(" in kit


def test_the_feature_link_and_the_document_cards_are_in_the_guide():
    """Standing order 13: the Guide names both new answer parts in the words the answer uses."""
    from tessellate.ai.help_chat import HELP_TOPICS

    body = " ".join(str(t["body"]) for t in HELP_TOPICS)
    assert "ends with a Show me link to that tool" in body
    assert "a card shows each note and document it" in body



# --- 5. an answer that cites only documents lists no unrelated recent notes (L-chat-661) ---


def test_an_answer_citing_only_documents_does_not_list_recent_notes(ask):
    turn, ids = ask
    meta = turn("code editor")["meta"][-1]
    #: Two unrelated notes were listed under the mode "recent" beside an answer built from two documents.
    assert meta["search_mode"] != "recent", meta["search_mode"]
    #: The column lists the two documents it was built from, and no note (the owner, 2026-12-13: "not just
    #: notes"; it said "No matching records." before documents could be records).
    rows = [(r.get("kind"), r["id"]) for r in meta["raw_results"]]
    assert rows == [("document", ids["test-checklist"]), ("document", ids["windows-playtest notes"])], rows


def test_a_document_mark_is_named_by_its_title_not_its_markdown():
    source = frontend_text("js/answer-cite.js")
    #: Any item (a document first) is named by its title since L-chat-666: `item` is `isItemRow(g)`.
    assert "const item = isItemRow(g);" in source
    assert re.search(r'item && g\.title \? citationName\(g\.title\)', source)
