"""Every search box asks the one engine (WORLD_CLASS_PLAN B3, OPEN.md
"search-one-surface"; search-boot-1005).

Before: the Notes list and the Library each had a second ranking path,
`GET /entries?q=...&semantic=true` (cosine only, notes only, a 25-note cap),
the Notes list's own parser did not know `kind:`, `has:` or `space:` (they
were read as plain words and matched nothing), and the palette matched the
loaded page of notes in the browser. `GET /search` is the engine every
content search now calls (the palette stopped searching content at all in
INBOX 666: it hands typed text to Find anything); each surface keeps its own look and its own result shape.

Two halves, because the suite cannot see the DOM: the backend half proves
the engine answers whatever the old path answered (same notes for a
fixture), and the frontend half is a lint that a surface *calls* `/search`
and no longer calls the old path.
"""

from __future__ import annotations

import re

from tests._app_js import JS_DIR
from tests import _js_scope
from tests._app_js import frontend_text


def _note(client, content: str, **extra) -> int:
    reply = client.post("/entries", json={"content": content, **extra})
    assert reply.status_code in (200, 201), reply.text
    return reply.json()["id"]


def _engine_ids(client, q: str, **params) -> list[int]:
    reply = client.get("/search", params={"q": q, "kind": "note", "limit": 50, **params})
    assert reply.status_code == 200, reply.text
    return [hit["id"] for hit in reply.json()["hits"] if hit["kind"] == "note"]


def _semantic_ids(client, q: str) -> list[int]:
    reply = client.get("/entries", params={"q": q, "semantic": "true"})
    assert reply.status_code == 200, reply.text
    return [row["id"] for row in reply.json()]


# --- backend parity: the engine answers what the old path answered ----------------


def test_the_engine_finds_every_note_the_semantic_list_found(ai_client):
    milk = _note(ai_client, "buy milk and eggs on the way home")
    garden = _note(ai_client, "Planted the garden beds today")
    _note(ai_client, "a pun about a scarecrow")
    for q in ("shopping", "milk", "garden"):
        old = _semantic_ids(ai_client, q)
        new = _engine_ids(ai_client, q)
        assert set(old) <= set(new), (q, old, new)
    assert milk in _engine_ids(ai_client, "shopping")
    assert garden in _engine_ids(ai_client, "garden")


def test_the_engine_hit_carries_what_a_list_needs_to_place_it(ai_client):
    """The Notes list renders from `GET /entries?ids=`, in the order of the
    hits, so a hit's id and its flags are the contract."""
    keep = _note(ai_client, "buy milk and eggs on the way home")
    gone = _note(ai_client, "buy milk and bread at the shop")
    response = ai_client.delete(f"/entries/{gone}")
    assert response.status_code in (200, 204)
    hits = ai_client.get("/search", params={"q": "milk", "kind": "note"}).json()["hits"]
    flags = {hit["id"]: hit["flags"] for hit in hits}
    assert keep in flags
    # The bin is indexed (it stays searchable) and says so; the list's own
    # read by ids is what keeps it out of the Notes view.
    assert "deleted" in flags.get(gone, ["deleted"])
    rows = ai_client.get("/entries", params={"ids": f"{keep},{gone}"}).json()
    assert [row["id"] for row in rows] == [keep]


def test_operators_the_notes_parser_does_not_know_are_the_engines(client):
    plain = _note(client, "harbour walk with the dog")
    linked = _note(client, "harbour notes, tied to the walk")
    response = client.post(f"/entries/{linked}/links", json={"target_id": plain})
    assert response.status_code in (200, 201)
    # `kind:` is honoured as an operator, with no `kind` parameter.
    reply = client.get("/search", params={"q": "kind:note harbour", "limit": 50}).json()
    assert {plain, linked} <= {hit["id"] for hit in reply["hits"]}
    none = client.get("/search", params={"q": "kind:document harbour", "limit": 50}).json()
    assert not [hit for hit in none["hits"] if hit["kind"] == "note"]
    # `has:link` narrows to the notes that are linked (both ends of a link).
    third = _note(client, "harbour sunrise, unconnected")
    ids = _engine_ids(client, "has:link harbour")
    assert linked in ids and third not in ids
    # `space:` narrows to a space; the default space holds both.
    assert {plain, linked, third} <= set(_engine_ids(client, "space:default harbour"))
    assert _engine_ids(client, "space:nowhere harbour") == []


# --- frontend: each surface calls /search -----------------------------------------


def _read(name: str) -> str:
    return (JS_DIR / name).read_text(encoding="utf-8")


def _function(text: str, name: str) -> str:
    """The source of `function name(` or `async function name(`, to its closing
    brace at column 0."""
    match = re.search(rf"^(?:async )?function {re.escape(name)}\(", text, re.M)
    assert match, f"{name} not found"
    end = re.search(r"^\}", text[match.start():], re.M)
    assert end, f"{name} has no closing brace"
    return text[match.start(): match.start() + end.end()]


def test_the_notes_list_semantic_toggle_asks_the_engine():
    #: Moved out of `_loadEntries` into notes-lazy.js (INBOX 1525, the gzip budget); the ask is the same.
    body = _function(_read("notes-list.js"), "_loadEntries")
    assert "semantic=true" not in body and "loadSemanticEntries(" in body
    ask = _function(_read("notes-lazy.js"), "loadSemanticEntries")
    assert "semantic=true" not in ask and "/search?q=" in ask


def test_the_notes_list_asks_the_engine_for_its_operators():
    text = _read("notes-list.js")
    parse = _function(text, "parseNoteQuery")
    assert "engine" in parse
    matches = _function(text, "matchesSearch")
    assert "engineQueryIds(" in matches
    #: Audit 1031 N16: every page of the answer, not the first 50 (the pager is inside `engineQueryIds`
    #: since INBOX 1525, which paid the global name for `fullEntry`).
    ids = _function(text, "engineQueryIds")
    assert "/search?q=" in ids and "page=${page}" in ids


def test_the_library_semantic_toggle_asks_the_engine():
    body = _function(frontend_text("library.js"), "refreshLibrarySemantic")
    assert "/search?q=" in body
    assert "kind=note" in body


def test_the_palette_does_not_search_content():
    """INBOX 666: the palette is commands and places; content search is Find
    anything's. Audit 1018 (item 10) moved one thing: the top three notes
    whose title matches are offered under the commands, from one `/search`
    ask limited to `kind=note`. Nothing else is searched, no engine state is
    held, and no documents, reminders, conversations, files or boards are
    listed."""
    text = _js_scope.unwrapped(_read("app-palette.js"))
    code = re.sub(r"//.*", "", text)
    assert code.count("/search") == 1 and "kind=note&limit=${PALETTE_NOTE_ASK}" in code
    assert "paletteAskEngine" not in text and "paletteEngine" not in text
    matches = _function(text, "paletteMatches")
    for group in ("Notes", "Documents", "Reminders", "Conversations", "Files", "Boards & maps"):
        assert f'group: "{group}"' not in matches, group
    assert "allEntries" not in matches and "paletteReminders" not in text


def test_the_palette_ends_with_a_row_that_opens_find_anything():
    """Typed text always ends the palette's list with one row, "Search
    everything for", which closes the palette and opens Find anything with the
    text in its field (`openFinder` searches at once). With no command matching
    it is the only row, so it is the lit one."""
    text = _js_scope.unwrapped(_read("app-palette.js"))
    matches = _function(text, "paletteMatches")
    assert r"Search everything for \u201c" in matches
    assert "openFinder(" in matches
    assert "handoff" in matches
    ret = matches[matches.rindex("return ["):]
    assert ret.index("...shownCommands") < ret.index("handoff")
    # Not counted as a feature in the usage ledger.
    assert "handoff" in _function(text, "paletteRun")
    # openFinder takes the text and runs the search.
    finder = _function(_read("search.js"), "openFinder")
    assert "prefill" in finder and "finderSearch()" in finder


def test_find_anything_lists_its_actions_after_the_content_groups():
    """INBOX 666: the actions group (INBOX 270) sorts after every content kind."""
    text = _read("search.js")
    kinds = text[text.index("const FINDER_KINDS = ["):]
    kinds = kinds[: kinds.index("];")]
    keys = re.findall(r'key: "(\w+)"', kinds)
    assert keys[-1] == "action" and keys.index("note") < keys.index("action")


def test_no_surface_still_reads_the_second_ranking_path():
    """`/entries?...&semantic=true` is the second ranking path the engine
    replaced; nothing in the frontend asks for it any more."""
    offenders = [
        path.name
        for path in sorted(JS_DIR.glob("*.js"))
        if "semantic=true" in path.read_text(encoding="utf-8")
    ]
    assert not offenders, offenders


def test_every_operator_the_notes_filter_names_is_one_the_finder_knows():
    """Audit 1031 N1: two grammars shared operator words and read some differently.
    The filter box's bare-operator list (`tag:`, `cat:`, `in:`, ...) is the list of words
    it knows; the server's parser must take each as an operator, never as a word it
    warns about, so a query typed in one box means the same in the other."""
    from tessellate.search.query import understand

    text = (JS_DIR / "notes-list.js").read_text(encoding="utf-8")
    bare = re.search(r"if \(/\^\(([^)]*)\)\$/\.test\(lower\)\) continue;", text)
    assert bare, "the filter box's bare-operator line moved"
    names = {alt.rstrip(":#?").rstrip(":") for alt in bare.group(1).split("|") if alt.endswith(":") or alt.endswith(":#?")}
    assert {"tag", "category", "cat", "in", "title", "is", "kind", "has", "space"} <= names
    for name in sorted(names):
        notices = understand(f"{name}:something").notices
        assert not [n for n in notices if f"{name}:," in n], (name, notices)


def test_a_missing_meaning_engine_is_named_where_its_absence_shows():
    """Audit 1031 N25: "No similar notes found." and a Semantic toggle that changed
    nothing said nothing about the engine that was not there. One predicate
    (`meaningEngineMissing`, from `/models/status`: not ready and not still warming)
    feeds the Similar panel, the graph's Similar notes and the toggle."""
    lists = (JS_DIR / "notes-list.js").read_text(encoding="utf-8")
    assert "embedding_ready === false" in lists and "!modelStatus.embedding_warming" in lists
    for name, marker in (("note-panels.js", "meaningEngineMissing()"), ("graph.js", "meaningEngineMissing()"), ("phone-shell.js", "MEANING_ENGINE_WORDS")):
        assert marker in (JS_DIR / name).read_text(encoding="utf-8"), name


def test_the_filter_words_survive_a_reload_in_the_tab():
    """Audit 1031 N44: the hash kept the open note and the sort was remembered, but the
    filter box came back empty. sessionStorage holds the words (a new window starts
    clean), written from `renderEntries` so every path that changes the box is covered
    and read at load by notes-list.js, before the first render could forget them."""
    text = (JS_DIR / "notes-list.js").read_text(encoding="utf-8")
    assert 'sessionStorage.getItem("note-filter")' in text
    assert "rememberNoteFilter(noteSearch);" in _function(text, "renderEntries")
    assert text.index('sessionStorage.getItem("note-filter")') < text.index("function renderEntries(")


def test_the_sort_survives_a_reload_with_words_in_the_filter_box():
    """Audit 1031 N44, the sort half: a reload with words in the box lost the saved sort and logged
    five ReferenceErrors, because the load-time restore called `$("note-search")`, which built the
    Notes surface mid-load and ran hooks queued for files not yet loaded (settings-wiring.js then
    stopped before it read `notes-sort`). Both restores now read storage only; the boxes are
    filled under `onSurface`. (Measured in the app: sort az + filter harbor came back az + harbor.)"""
    lists = (JS_DIR / "notes-list.js").read_text(encoding="utf-8")
    restore = lists[lists.index('sessionStorage.getItem("note-filter")') : lists.index("function rememberNoteFilter")]
    assert '$("note-search")' in restore and 'onSurface("notes"' in restore
    assert restore.index('onSurface("notes"') < restore.index('$("note-search")')
    wiring = (JS_DIR / "settings-wiring.js").read_text(encoding="utf-8")
    load = wiring[wiring.index('prefs.get("notes-sort")') - 40 : wiring.index('onSurface("notes"', wiring.index('prefs.get("notes-sort")'))]
    assert "$(" not in load, "the saved sort is read without touching the Notes surface"
    assert "noteSort = prefs.get(" in load


def test_tag_counts_and_negated_categories_in_the_finder(client):
    def note(content, category, tags):
        reply = client.post("/entries", json={"content": content, "category": category, "tags": tags})
        assert reply.status_code in (200, 201), reply.text
        return reply.json()["id"]

    none = note("orchid watering notes", "Garden", [])
    one = note("orchid repotting notes", "Garden", ["plants"])
    two = note("orchid feeding notes", "Home", ["plants", "weekly"])
    three = note("orchid shelf notes", "Home", ["plants", "weekly", "shelf"])
    every = {none, one, two, three}
    assert set(_engine_ids(client, "orchid tags:<2")) == {none, one}
    assert set(_engine_ids(client, "orchid tags:0")) == {none}
    assert set(_engine_ids(client, "orchid tags:>=2")) == {two, three}
    assert set(_engine_ids(client, "orchid tags:2")) == {two}
    assert set(_engine_ids(client, "orchid tags:<=1")) == {none, one}
    assert set(_engine_ids(client, "orchid tags:>1")) == {two, three}
    assert set(_engine_ids(client, "orchid -cat:Garden")) == {two, three}
    assert set(_engine_ids(client, "orchid -category:Home")) == {none, one}
    assert set(_engine_ids(client, "orchid cat:Home tags:3")) == {three}
    # With no words at all the filters still answer, and a plain word is not read as an operator.
    assert set(_engine_ids(client, "tags:0 cat:Garden")) >= {none}
    assert set(_engine_ids(client, "orchid")) >= every
