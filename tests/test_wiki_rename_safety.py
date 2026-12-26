"""A rename rewrites people's own words: what it must never do (hub review of the 1222 links work)."""

from __future__ import annotations

import pytest
from tests._clock import cpu_now

from tessellate.core import deps, spacelock, vault
from tessellate.entry import manager

PASSWORD = "testpassword123"


@pytest.fixture(autouse=True)
def signed_in(client):
    vault.close()
    spacelock.close_all()
    token = client.post("/auth/setup", json={"password": PASSWORD}).json()["token"]
    client.headers.update({"X-Auth-Token": token})
    yield
    spacelock.close_all()
    vault.close()


def _ok(response):
    assert response.status_code in (200, 201), response.text
    return response.json()


def _note(client, content, **headers):
    return _ok(client.post("/entries", json={"content": content}, headers=headers))


def _document(client, title, content="", **headers):
    return _ok(client.post("/documents", json={"title": title, "content": content}, headers=headers))


def _board(client, name):
    return _ok(client.post("/whiteboard/boards", json={"name": name, "type": "map"}))


def _private(client, entry_id):
    _ok(client.post(f"/entries/{entry_id}/privacy", json={"private": True}))


def _edit(client, entry_id, content):
    return _ok(client.put(f"/entries/{entry_id}", json={"content": content}))


def _retitle(client, document_id, title, **headers):
    return _ok(client.put(f"/documents/{document_id}", json={"title": title}, headers=headers))


def _content(client, kind, item_id):
    return _ok(client.get(f"/{kind}/{item_id}"))["content"]


def _ask(client, kind, item_id, old, preview=False, **headers):
    return client.post(f"/{kind}/{item_id}/wiki-rename", json={"old": old, "preview": preview}, headers=headers)


# --- 1: a private name is written nowhere outside its private place ---


def test_a_private_maps_new_name_is_not_written_into_public_notes(client):
    board = _board(client, "House jobs")
    note = _note(client, "See [[House jobs]]")
    _private(client, board["id"])
    _ok(client.put(f"/whiteboard/boards/{board['id']}", json={"title": "VIOLETOTTER"}))

    offer = _ok(_ask(client, "entries", board["id"], "House jobs", preview=True))
    assert offer["blocked"] == "private"
    assert _ask(client, "entries", board["id"], "House jobs").status_code == 422
    assert _content(client, "entries", note["id"]) == "See [[House jobs]]"


def test_a_private_spaces_document_name_is_not_written_from_all_spaces(client):
    space = _ok(client.post("/spaces", json={"name": "Vault", "is_private": True}))["id"]
    _ok(client.post("/private-spaces/unlock", json={"secret": PASSWORD}))
    note = _note(client, "See [[Alpha]]")
    inside = {"X-Workspace-ID": space}
    document = _document(client, "Alpha", **inside)
    _retitle(client, document["id"], "VIOLETOTTER", **inside)

    every = {"X-Workspace-ID": "all"}
    #: A rename in a private space reads that space only (roam 1226 N6): the public note is not its holder.
    offer = _ok(_ask(client, "documents", document["id"], "Alpha", preview=True, **every))
    assert (offer["notes"], offer["documents"]) == (0, 0)
    assert _ok(_ask(client, "documents", document["id"], "Alpha", **every))["rewritten"] == 0
    assert _content(client, "entries", note["id"]) == "See [[Alpha]]"


def test_private_notes_that_keep_the_old_name_are_counted_not_touched(client):
    target = _document(client, "Alpha")
    _note(client, "See [[Alpha]]")
    secret = _note(client, "Secretly [[Alpha]]")
    _private(client, secret["id"])
    _retitle(client, target["id"], "Gamma")

    offer = _ok(_ask(client, "documents", target["id"], "Alpha", preview=True))
    assert (offer["notes"], offer["private"]) == (1, 1)
    done = _ok(_ask(client, "documents", target["id"], "Alpha"))
    assert (done["rewritten"], done["private"]) == (1, 1)
    assert _content(client, "entries", secret["id"]) == "Secretly [[Alpha]]"

    vault.close()
    _note(client, "Also [[Alpha]]")
    offer = _ok(_ask(client, "documents", target["id"], "Alpha", preview=True))
    assert offer["locked"] is True and "private" not in offer


# --- 2: a new name the link could not mean ---


def test_a_new_name_another_note_already_has_is_not_written(client):
    _note(client, "Beta")
    target = _note(client, "Alpha")
    holder = _note(client, "See [[Alpha]]")
    saved = _edit(client, target["id"], "Beta")

    assert saved["wiki_rename"]["blocked"] == "taken"
    assert _ask(client, "entries", target["id"], "Alpha").status_code == 422
    assert _content(client, "entries", holder["id"]) == "See [[Alpha]]"


@pytest.mark.parametrize("name", ["Tea | coffee", "Tea #2", "Tea [new]", "T" * 121])
def test_a_new_name_a_link_cannot_hold_is_not_written(client, name):
    target = _document(client, "Tea")
    holder = _note(client, "See [[Tea]]")
    _retitle(client, target["id"], name)

    offer = _ok(_ask(client, "documents", target["id"], "Tea", preview=True))
    assert offer["blocked"] == "unwritable"
    assert _ask(client, "documents", target["id"], "Tea").status_code == 422
    assert _content(client, "entries", holder["id"]) == "See [[Tea]]"


# --- 3: one reading of a name, for the screen and the rewrite ---


def test_a_name_that_only_starts_like_the_old_one_is_left_alone(client):
    target = _note(client, "C")
    _note(client, "C#m chords")
    holder = _note(client, "[[C]] [[C#Part]] [[C# tips]] [[C#m chords]] [[C|see]]")
    _edit(client, target["id"], "D")

    _ok(_ask(client, "entries", target["id"], "C"))
    assert _content(client, "entries", holder["id"]) == "[[D]] [[D#Part]] [[C# tips]] [[C#m chords]] [[D|see]]"


def test_a_note_rename_leaves_the_links_a_document_reads_as_a_document(client):
    named = _document(client, "Plan")
    target = _note(client, "Plan")
    in_document = _document(client, "Index", "[[Plan]]")
    in_note = _note(client, "[[Plan]] soon")
    _edit(client, target["id"], "Scheme")

    _ok(_ask(client, "entries", target["id"], "Plan"))
    assert _content(client, "entries", in_note["id"]) == "[[Scheme]] soon"
    assert _content(client, "documents", in_document["id"]) == "[[Plan]]"
    assert named["title"] == "Plan"


def test_a_document_rename_leaves_the_links_a_note_reads_as_a_note(client):
    target = _document(client, "Plan")
    _note(client, "Plan")
    in_document = _document(client, "Index", "[[Plan]]")
    in_note = _note(client, "[[Plan]] soon")
    _retitle(client, target["id"], "Scheme")

    _ok(_ask(client, "documents", target["id"], "Plan"))
    assert _content(client, "documents", in_document["id"]) == "[[Scheme]]"
    assert _content(client, "entries", in_note["id"]) == "[[Plan]] soon"


# --- 4: accents ---


def test_names_with_accents_match_whatever_the_case(client):
    first = _document(client, "Éclair")
    _document(client, "ÉCLAIR")
    holder = _note(client, "See [[éclair]]")
    _retitle(client, first["id"], "Bun")
    assert _ok(_ask(client, "documents", first["id"], "Éclair", preview=True))["notes"] == 0

    target = _note(client, "Ärger")
    other = _note(client, "see [[ärger]] now")
    _edit(client, target["id"], "Calm")
    _ok(_ask(client, "entries", target["id"], "Ärger"))
    assert _content(client, "entries", other["id"]) == "see [[Calm]] now"
    assert _content(client, "entries", holder["id"]) == "See [[éclair]]"


def test_a_binned_item_with_an_accent_is_found(client):
    note = _note(client, "Émile")
    document = _document(client, "Ödland")
    client.delete(f"/entries/{note['id']}")
    client.delete(f"/documents/{document['id']}")

    found = _ok(client.get("/entries/wiki/missing", params={"name": "émile"}))["binned"]
    assert found and found["id"] == note["id"]
    found = _ok(client.get("/entries/wiki/missing", params={"name": "ödland"}))["binned"]
    assert found and found["id"] == document["id"]


# --- 5: all or nothing, and one Undo ---


def _five(client):
    target = _note(client, "Alpha")
    holders = [_note(client, f"{n} [[Alpha]]") for n in range(5)]
    _edit(client, target["id"], "Gamma")
    return target, holders


def test_a_failure_part_way_rewrites_nothing(client, monkeypatch):
    target, holders = _five(client)
    real, seen = manager.record_dates, []

    def breaks(session, entry, now=None):
        seen.append(entry.id)
        if len(seen) == 3:
            raise RuntimeError("disk full")
        return real(session, entry, now)

    monkeypatch.setattr(manager, "record_dates", breaks)
    with pytest.raises(RuntimeError):
        _ask(client, "entries", target["id"], "Alpha")
    for n, holder in enumerate(holders):
        assert _content(client, "entries", holder["id"]) == f"{n} [[Alpha]]"


def test_one_undo_request_puts_every_holder_back(client):
    target, holders = _five(client)
    done = _ok(_ask(client, "entries", target["id"], "Alpha"))
    assert done["rewritten"] == 5

    back = _ok(client.post("/entries/wiki/undo", json={"notes": done["notes"], "documents": done["documents"]}))
    assert back["restored"] == 5
    for n, holder in enumerate(holders):
        assert _content(client, "entries", holder["id"]) == f"{n} [[Alpha]]"


# --- 6 and 7: code, shelved documents, board text boxes ---


def test_links_written_as_code_stay_as_typed(client):
    target = _document(client, "Alpha")
    typed = "`[[Alpha]]` [[Alpha]]\n\n```\n[[Alpha]]\n```\n``a ` [[Alpha]]`` end [[Alpha]]"
    holder = _note(client, typed)
    _retitle(client, target["id"], "Gamma")

    _ok(_ask(client, "documents", target["id"], "Alpha"))
    assert _content(client, "entries", holder["id"]) == (
        "`[[Alpha]]` [[Gamma]]\n\n```\n[[Alpha]]\n```\n``a ` [[Alpha]]`` end [[Gamma]]"
    )


def test_shelved_documents_are_rewritten_and_board_text_boxes_are_counted(client):
    target = _document(client, "Alpha")
    shelved = _document(client, "Old index", "[[Alpha]]")
    _ok(client.put(f"/documents/{shelved['id']}/archive"))
    board = _board(client, "Wall")
    box = {"board_id": board["id"], "kind": "text", "x": 0, "y": 0, "width": 200, "height": 60, "data": {"content": "go [[Alpha]]"}}
    _ok(client.post("/whiteboard/objects", json=box))
    _retitle(client, target["id"], "Gamma")

    offer = _ok(_ask(client, "documents", target["id"], "Alpha", preview=True))
    assert (offer["documents"], offer["boxes"]) == (1, 1)
    done = _ok(_ask(client, "documents", target["id"], "Alpha"))
    assert (done["rewritten"], done["boxes"]) == (1, 1)
    assert _content(client, "documents", shelved["id"]) == "[[Gamma]]"


def test_a_binned_board_is_named_as_a_board_so_restore_reaches_it(client):
    board = _board(client, "House jobs")
    client.delete(f"/entries/{board['id']}")

    found = _ok(client.get("/entries/wiki/missing", params={"name": "House jobs"}))["binned"]
    assert (found["kind"], found["id"]) == ("board", board["id"])
    assert _ok(client.post(f"/bin/board/{board['id']}/restore"))["restored"] is True


def test_undo_leaves_what_it_cannot_put_back_and_restores_the_rest(client):
    target = _document(client, "Alpha")
    holder = _document(client, "Index", "[[Alpha]]")
    note = _note(client, "[[Alpha]]")
    _retitle(client, target["id"], "Gamma")
    done = _ok(_ask(client, "documents", target["id"], "Alpha"))
    gone = [{"id": holder["id"], "revision_id": 999999, "wrote": "-"}]

    back = _ok(client.post("/entries/wiki/undo", json={"notes": done["notes"], "documents": gone}))
    assert back["restored"] == 1
    assert _content(client, "entries", note["id"]) == "[[Alpha]]"
    assert _content(client, "documents", holder["id"]) == "[[Gamma]]"


# --- second review of the 1222 links work ---

PROPS = "---\ntype: plan\n---\n"


def test_a_note_with_a_properties_block_is_renamed_by_its_name_not_its_fence(client):
    item = _note(client, PROPS + "# Old\nbody")
    linker = _note(client, "See [[Old]]")
    saved = _edit(client, item["id"], PROPS + "# New\nbody")
    assert saved["wiki_rename"]["new"] == "New"
    _ok(_ask(client, "entries", item["id"], "Old"))
    assert _content(client, "entries", linker["id"]) == "See [[New]]"


def test_a_documents_undo_survives_the_autosave_that_follows(client):
    target = _document(client, "Old")
    holder = _document(client, "Holder", "See [[Old]]")
    _retitle(client, target["id"], "New")
    _ok(_ask(client, "documents", target["id"], "Old"))
    #: An autosave inside the history's quiet window: it must not fold into the row Undo reads.
    _ok(client.put(f"/documents/{holder['id']}", json={"content": "See [[New]] typed after"}))
    from tessellate.repo import documents as documents_repo

    with deps.get_db().session() as session:
        kept = [row.content for row in documents_repo.revisions(session, holder["id"])]
    assert "See [[Old]]" in kept


@pytest.mark.parametrize("kind", ["entries", "documents"])
def test_undo_never_takes_away_words_typed_since(client, kind):
    target = _document(client, "Old")
    make = (lambda t: _note(client, t)) if kind == "entries" else (lambda t: _document(client, "Holder", t))
    holder = make("See [[Old]]")
    _retitle(client, target["id"], "New")
    done = _ok(_ask(client, "documents", target["id"], "Old"))
    _ok(client.put(f"/{kind}/{holder['id']}", json={"content": "See [[New]] and more words"}))
    assert _ok(client.post("/entries/wiki/undo", json=done))["restored"] == 0
    assert _content(client, kind, holder["id"]) == "See [[New]] and more words"


def _imported(entry_id, path):
    from tessellate.core.database import Entry

    with deps.get_db().session() as session:
        session.get(Entry, entry_id).source_path = path
        session.commit()


def test_a_link_an_imported_files_name_answers_is_not_taken_over(client):
    vault_note = _note(client, "Heading written by the importer")
    _imported(vault_note["id"], "Projects/Old.md")
    board = _board(client, "Old")
    linker = _note(client, "See [[Old]]")
    _ok(client.put(f"/whiteboard/boards/{board['id']}", json={"title": "New"}))
    offer = _ok(_ask(client, "entries", board["id"], "Old", preview=True))
    assert offer["notes"] == 0
    _ask(client, "entries", board["id"], "Old")
    assert _content(client, "entries", linker["id"]) == "See [[Old]]"


def test_a_name_a_note_only_starts_with_is_what_a_note_reads_first(client):
    #: A note's [[Old]] reads "Old ideas" before the document "Old".
    _note(client, "Old ideas")
    target = _document(client, "Old")
    linker = _note(client, "See [[Old]]")
    _retitle(client, target["id"], "New")
    assert _ok(_ask(client, "documents", target["id"], "Old", preview=True))["notes"] == 0
    assert _content(client, "entries", linker["id"]) == "See [[Old]]"


@pytest.mark.parametrize(
    "text",
    ["\\[[Old]]", "https://x.test/?q=[[Old]]", "<!-- [[Old]] -->"],
)
def test_escaped_links_urls_and_comments_stay_as_typed(client, text):
    target = _document(client, "Old")
    linker = _note(client, f"{text}\nand [[Old]]")
    _retitle(client, target["id"], "New")
    _ok(_ask(client, "documents", target["id"], "Old"))
    assert _content(client, "entries", linker["id"]) == f"{text}\nand [[New]]"


def test_locked_with_only_private_holders_says_they_keep_the_old_name(client):
    target = _document(client, "Old")
    holder = _note(client, "See [[Old]]")
    _private(client, holder["id"])
    _retitle(client, target["id"], "New")
    vault.close()
    offer = _ok(_ask(client, "documents", target["id"], "Old", preview=True))
    assert offer["locked"] is True and offer["notes"] == 0


def test_a_new_name_already_written_somewhere_is_said(client):
    target = _document(client, "B")
    _note(client, "[[A]] [[B]]")
    _retitle(client, target["id"], "A")
    assert _ok(_ask(client, "documents", target["id"], "B", preview=True))["already"] == 1


def test_locked_with_only_a_private_holder_of_a_notes_name_is_said_too(client):
    target = _note(client, "Old")
    holder = _note(client, "See [[Old]]")
    _private(client, holder["id"])
    _edit(client, target["id"], "New")
    vault.close()
    assert _ok(_ask(client, "entries", target["id"], "Old", preview=True))["locked"] is True


@pytest.mark.parametrize("filler", ["QUJD" * 20000, "<!--" * 20000, "a://" * 20000], ids=["letters", "comments", "addresses"])
def test_a_long_run_of_text_does_not_stall_the_rewrite(filler):
    """One save took 21 s on 40,000 letters: a pattern retried at every one of them."""
    from tessellate.entry import wiki_names

    swap = wiki_names._swapper(None, "Old", "New")
    started = cpu_now()
    out = swap(f"see [[Old]]\n\n{filler}")
    assert cpu_now() - started < 3  # linear is milliseconds; quadratic was tens of seconds
    assert out.startswith("see [[New]]")
