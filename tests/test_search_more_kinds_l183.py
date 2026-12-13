"""L-general-183: Find anything finds the kinds the index does not hold: spaces, saved searches and filters,
templates, flashcard and quiz sets, and meetings as a kind of their own. Every fixture row carries made-up words."""

from __future__ import annotations

import json

import pytest

from tessellate.core import deps
from tessellate.core.database import Document, Entry, EntryProperty, Space


@pytest.fixture()
def extra_notebook(session):
    session.add(Space(id="zorbspace-id", name="Zorbspace", icon="ph-folder"))
    session.add(Space(id="sealed", name="Zorbsealed", icon="ph-lock", is_private=True))
    deck = Document(title="Flashcards: zorbdeck", content="# Flashcards: zorbdeck\n\n**Q:** quillfern\n**A:** answer", file_type="md", properties=json.dumps({"study": {"kind": "deck", "cards": 1}}))
    quiz = Document(title="Quiz: zorbquiz", content="# Quiz\n", file_type="md", properties=json.dumps({"study": {"kind": "quiz"}}))
    plain = Document(title="zorbplain", content="zorbdeck words", file_type="md")
    meeting = Entry(content="# Zorbmeeting with Sam\nthe quillmeet agenda", tags="[]")
    note = Entry(content="# zorbnote about nothing", tags="[]")
    session.add_all([deck, quiz, plain, meeting, note])
    session.flush()
    session.add(EntryProperty(entry_id=meeting.id, key="type", value="Meeting"))
    session.commit()
    config = deps.get_config()
    config.set_preference("saved_finds", [{"name": "Zorbfind", "query": "tag:work quillfind"}])
    config.set_preference("saved_searches", [{"name": "Zorbfilter", "query": "is:pinned"}])
    config.set_preference("custom_templates", [{"name": "Zorbtemplate", "content": "# Zorbtemplate\nquilltext", "description": ""}])
    return {"deck": deck.id, "quiz": quiz.id, "plain": plain.id, "meeting": meeting.id, "note": note.id}


def _found(client, q, **params):
    return {(h["kind"], h["id"]): h for h in client.get("/search", params={"q": q, **params}).json()["hits"]}


def test_a_space_is_found_by_name_and_a_private_one_is_not(client, extra_notebook):
    found = _found(client, "zorbspace")
    assert ("space", "zorbspace-id") in found and found[("space", "zorbspace-id")]["type"] == "Space"
    assert not [key for key in _found(client, "zorbsealed") if key[0] == "space"]


def test_a_saved_search_and_a_saved_filter_are_views_found_by_name_and_query(client, extra_notebook):
    assert ("view", "Zorbfind") in _found(client, "zorbfind")
    assert ("view", "Zorbfind") in _found(client, "quillfind")
    found = _found(client, "zorbfilter")
    assert found[("view", "Zorbfilter")]["source"] == "saved_searches" and found[("view", "Zorbfilter")]["type"] == "Saved filter"


def test_a_template_is_found_by_name_and_text(client, extra_notebook):
    assert ("template", "Zorbtemplate") in _found(client, "zorbtemplate")
    assert ("template", "Zorbtemplate") in _found(client, "quilltext")


def test_a_flashcard_deck_and_a_quiz_are_study_sets_and_a_plain_document_is_not(client, extra_notebook):
    found = _found(client, "zorbdeck")
    assert found[("study", extra_notebook["deck"])]["type"] == "Flashcards"
    assert ("study", extra_notebook["plain"]) not in found and ("document", extra_notebook["plain"]) in found
    assert _found(client, "zorbquiz")[("study", extra_notebook["quiz"])]["type"] == "Quiz"
    assert ("study", extra_notebook["deck"]) in _found(client, "quillfern")


def test_a_meeting_is_its_own_kind_and_shows_once(client, extra_notebook):
    found = _found(client, "zorbmeeting")
    assert ("meeting", extra_notebook["meeting"]) in found and ("note", extra_notebook["meeting"]) not in found
    assert ("meeting", extra_notebook["meeting"]) in _found(client, "quillmeet")
    assert ("note", extra_notebook["note"]) in _found(client, "zorbnote") and not [k for k in _found(client, "zorbnote") if k[0] == "meeting"]


def test_a_kind_filter_names_the_extra_kinds_alone_or_with_the_index(client, extra_notebook):
    only = _found(client, "zorb", kind="space,template")
    assert {key[0] for key in only} == {"space", "template"}
    mixed = _found(client, "zorb", kind="note,meeting")
    assert {key[0] for key in mixed} == {"note", "meeting"}


def test_found_counts_every_extra_kind(client, extra_notebook):
    body = client.get("/search", params={"q": "zorb"}).json()
    assert {"space", "view", "template", "study", "meeting"} <= set(body["found"])
    assert body["found"]["space"] == 1 and body["found"]["view"] == 2 and body["found"]["study"] == 2


def test_an_operator_only_query_reads_no_extras(client, extra_notebook):
    assert not [k for k in _found(client, "tag:work") if k[0] in {"space", "view", "template", "study", "meeting"}]


def test_the_finder_has_a_chip_and_an_opener_for_every_extra_kind():
    import re

    from tessellate.search.extras import EXTRA_KINDS
    from tests._app_js import frontend_text

    js = frontend_text("search.js")
    for kind in EXTRA_KINDS:
        assert re.search(r'\{ key: "%s", icon: "ph:[\w-]+"' % kind, js), f"no chip for {kind}"
        assert re.search(r"^  %s: " % kind, js, re.M), f"no opener for {kind}"


def test_a_snippet_opens_on_the_snippet_itself_not_only_the_library_tab():
    """L-general-184: the finder's snippet row reads the snippet and shows it, falling back to the Library."""
    from tests._app_js import frontend_text

    assert 'hit.source === "snippets" ? finderState.kinds.openSnippet(hit)' in frontend_text("search.js")
    kinds = frontend_text("search-kinds.js")
    assert "/code-snippets" in kinds and "showDetailDialog(" in kinds and 'switchTab("library")' in kinds
