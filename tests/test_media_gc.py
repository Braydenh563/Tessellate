"""Orphaned `/media/` garbage collection (ROADMAP.md item 20a).

An upload is orphaned when nothing left in the notebook, a note, a
document, or a whiteboard image object, still points at it. The one case
worth getting exactly right: a private note's content is encrypted, so an
image referenced only from a currently-locked private note must never be
treated as unreferenced.
"""

from __future__ import annotations

import pytest
from sqlalchemy import text

from tessellate.core import vault


def _upload(ai_client, name="photo.png"):
    return ai_client.post(
        "/media/upload", files={"file": (name, b"\x89PNG\r\n\x1a\n", "image/png")}
    ).json()


def test_an_unreferenced_upload_is_orphaned(ai_client):
    uploaded = _upload(ai_client)

    listed = ai_client.get("/media/orphans").json()
    assert listed["skipped_private"] is False
    assert any(o["url"] == uploaded["url"] for o in listed["orphans"])


def test_an_upload_referenced_by_a_note_is_not_orphaned(ai_client):
    uploaded = _upload(ai_client)
    ai_client.post("/entries", json={"content": f"look at this: ![img]({uploaded['url']})"})

    listed = ai_client.get("/media/orphans").json()
    assert not any(o["url"] == uploaded["url"] for o in listed["orphans"])


def test_an_upload_referenced_by_a_document_is_not_orphaned(ai_client):
    uploaded = _upload(ai_client)
    ai_client.post("/documents", json={"title": "Doc", "content": f"![img]({uploaded['url']})"})

    listed = ai_client.get("/media/orphans").json()
    assert not any(o["url"] == uploaded["url"] for o in listed["orphans"])


def test_an_upload_referenced_by_a_whiteboard_image_object_is_not_orphaned(ai_client):
    uploaded = _upload(ai_client)
    ai_client.post(
        "/whiteboard/objects",
        json={"kind": "image", "data": {"url": uploaded["url"]}, "board_id": None},
    )

    listed = ai_client.get("/media/orphans").json()
    assert not any(o["url"] == uploaded["url"] for o in listed["orphans"])


def test_an_upload_a_map_topic_draws_is_not_orphaned(ai_client):
    """A picture in a mind map topic (MINDMAP_PLAN.md §12.1 item 2's fourth)
    is `data.image` on a `topic` object, not an `image` object of its own.

    This pass used to ask only for objects whose kind was `image`, which was
    every board object that could point at an upload on the day it was
    written. A picture topic's file would have been listed as an orphan and
    "clean up orphaned media" would have deleted it out from under a topic
    that is drawing it, which is the worst shape this screen can have: it
    destroys something while reporting that nothing uses it."""
    uploaded = _upload(ai_client)
    board = ai_client.post("/whiteboard/boards", json={"name": "Pictures", "type": "map"}).json()
    made = ai_client.post(
        "/whiteboard/objects",
        json={
            "kind": "topic",
            "board_id": board["id"],
            "data": {"content": "The photograph", "image": uploaded["url"]},
        },
    )
    assert made.status_code == 201, made.text

    listed = ai_client.get("/media/orphans").json()
    assert not any(o["url"] == uploaded["url"] for o in listed["orphans"])

    # And the Library says where it is used, rather than only that it is used.
    used = ai_client.get("/media").json()
    mine = next(row for row in used if row["url"] == uploaded["url"])
    assert any(place["kind"] == "board" for place in mine.get("used_by") or [])


def test_clean_deletes_only_orphans(ai_client):
    orphan = _upload(ai_client, "orphan.png")
    referenced = _upload(ai_client, "referenced.png")
    ai_client.post("/entries", json={"content": f"![img]({referenced['url']})"})

    result = ai_client.delete("/media/orphans").json()
    assert result["skipped_private"] is False

    remaining_urls = {row["url"] for row in ai_client.get("/media").json()}
    assert orphan["url"] not in remaining_urls
    assert referenced["url"] in remaining_urls
    assert ai_client.get(orphan["url"]).status_code == 404
    assert ai_client.get(referenced["url"]).status_code == 200


def test_a_locked_private_note_blocks_deletion_of_everything(ai_client, session):
    """The risky case: an image referenced only inside a private note whose
    vault is currently locked must never be deleted, nor may any other
    orphan, since the pass as a whole can no longer prove the list is
    complete.
    """
    from tessellate.core import vault

    vault.close()
    vault.create(session, "test-passphrase")
    session.commit()

    referenced_only_privately = _upload(ai_client, "private-ref.png")
    truly_orphaned = _upload(ai_client, "genuinely-orphaned.png")

    created = ai_client.post(
        "/entries", json={"content": f"secret: ![img]({referenced_only_privately['url']})"}
    ).json()
    ai_client.post(f"/entries/{created['id']}/privacy", json={"private": True})

    vault.close()  # lock it: the state a real "left the app open" session ends in

    dry_run = ai_client.get("/media/orphans").json()
    assert dry_run["skipped_private"] is True

    result = ai_client.delete("/media/orphans").json()
    assert result["skipped_private"] is True
    assert result["deleted"] == 0

    remaining_urls = {row["url"] for row in ai_client.get("/media").json()}
    assert referenced_only_privately["url"] in remaining_urls
    assert truly_orphaned["url"] in remaining_urls

    vault.close()


def test_an_upload_attached_to_a_saved_chat_turn_is_not_orphaned(ai_client):
    """A conversation stores its images as ids
    (TurnBody.image_media_ids), not `/media/…` markdown text, so this is a
    separate check from the note/document/whiteboard cases above, without
    it, every image ever sent in chat read as orphaned and "Clean orphaned
    media" would have deleted a real, sent attachment's file."""
    uploaded = _upload(ai_client)
    ai_client.post(
        "/conversations",
        json={
            "question": "what's in this photo?",
            "answer": "A photo.",
            "image_media_ids": [uploaded["id"]],
        },
    )

    listed = ai_client.get("/media/orphans").json()
    assert not any(o["url"] == uploaded["url"] for o in listed["orphans"])


def test_an_upload_only_ever_staged_for_chat_and_never_sent_is_still_orphaned(ai_client):
    """The other side of the fix above: an upload nothing has actually
    referenced yet (staged in the composer, never sent) must still show up
    as orphaned: this is not a blanket exemption for every image that
    passed through /media/upload."""
    uploaded = _upload(ai_client)

    listed = ai_client.get("/media/orphans").json()
    assert any(o["url"] == uploaded["url"] for o in listed["orphans"])


def test_clean_does_not_delete_an_image_attached_to_a_saved_chat_turn(ai_client):
    referenced = _upload(ai_client, "chat-image.png")
    orphan = _upload(ai_client, "orphan.png")
    ai_client.post(
        "/conversations",
        json={"question": "hi", "answer": "hello", "image_media_ids": [referenced["id"]]},
    )

    result = ai_client.delete("/media/orphans").json()
    assert result["skipped_private"] is False

    remaining_urls = {row["url"] for row in ai_client.get("/media").json()}
    assert referenced["url"] in remaining_urls
    assert orphan["url"] not in remaining_urls


def test_orphans_route_is_not_shadowed_by_the_upload_id_route(ai_client):
    """`/media/orphans` must resolve to the dedicated handler, not fall into
    `/media/{upload_id}` and 422 on trying to parse "orphans" as an int."""
    get_response = ai_client.get("/media/orphans")
    assert get_response.status_code == 200

    delete_response = ai_client.delete("/media/orphans")
    assert delete_response.status_code == 200


# --- the reverse question: where is this file used? -------------------------
#
# The Library's Files & Images gallery showed a thumbnail, a filename and two
# empty prompts, and could not answer the only question anyone brings to it, 
# what is this attached to? `usage_map` inverts the orphan scan to answer it.
# It shares `referenced_names` with that scan deliberately: a file the gallery
# called "used" while the collector called it orphaned would be a file deleted
# out from under a live note.


def test_usage_map_names_the_note_a_file_is_used_in(ai_client):
    uploaded = _upload(ai_client)
    ai_client.post("/entries", json={"content": f"# Lecture notes\nsee ![img]({uploaded['url']})"})

    listed = ai_client.get("/media").json()
    row = next(m for m in listed if m["url"] == uploaded["url"])
    assert [u["kind"] for u in row["used_by"]] == ["note"]
    assert "Lecture notes" in row["used_by"][0]["label"]
    assert row["usage_incomplete"] is False


def test_usage_map_names_the_document_a_file_is_used_in(ai_client):
    uploaded = _upload(ai_client)
    ai_client.post("/documents", json={"title": "Thesis", "content": f"![i]({uploaded['url']})"})

    listed = ai_client.get("/media").json()
    row = next(m for m in listed if m["url"] == uploaded["url"])
    assert [(u["kind"], u["label"]) for u in row["used_by"]] == [("document", "Thesis")]


def test_a_file_used_in_two_places_reports_both(ai_client):
    uploaded = _upload(ai_client)
    ai_client.post("/entries", json={"content": f"one ![i]({uploaded['url']})"})
    ai_client.post("/documents", json={"title": "Two", "content": f"![i]({uploaded['url']})"})

    listed = ai_client.get("/media").json()
    row = next(m for m in listed if m["url"] == uploaded["url"])
    assert sorted(u["kind"] for u in row["used_by"]) == ["document", "note"]


def test_an_unused_file_reports_no_usage(ai_client):
    """And says so as an empty list rather than omitting the field, so the UI
    can tell "not used" from "not checked", which is the distinction that
    stops it inviting someone to delete a file that a locked private note is
    still using."""
    uploaded = _upload(ai_client)

    listed = ai_client.get("/media").json()
    row = next(m for m in listed if m["url"] == uploaded["url"])
    assert row["used_by"] == []
    assert row["usage_incomplete"] is False


def test_usage_and_the_orphan_check_agree(ai_client):
    """The property that matters most: anything with usage must not be
    orphaned, and anything orphaned must have no usage."""
    used = _upload(ai_client, "used.png")
    unused = _upload(ai_client, "unused.png")
    ai_client.post("/entries", json={"content": f"![i]({used['url']})"})

    listed = {m["url"]: m for m in ai_client.get("/media").json()}
    orphan_urls = {o["url"] for o in ai_client.get("/media/orphans").json()["orphans"]}

    assert listed[used["url"]]["used_by"] != []
    assert used["url"] not in orphan_urls
    assert listed[unused["url"]]["used_by"] == []
    assert unused["url"] in orphan_urls


@pytest.fixture
def open_vault(session):
    """A note can only be made private once a vault exists, `POST
    /entries/{id}/privacy` answers 409 otherwise, which is what an earlier
    version of the test below actually hit. Opened by hand because these tests
    do not go through setup/unlock, and closed again so the state cannot leak
    into the next test."""
    vault.close()
    vault.create(session, "test-passphrase")
    session.commit()
    yield
    vault.close()


def test_a_private_note_contributes_the_link_but_not_its_words(ai_client, session, open_vault):
    """The label is rendered on a wall of thumbnails in the Library. The first
    line of a private note must not appear there, even with the vault unlocked
    and the content perfectly readable to the server.

    The connection itself is still reported: knowing *that* a file is in use is
    what stops it being deleted as an orphan. Only the wording is withheld, 
    the same answer `routes_documents._linked_notes` already gives a document's
    linked private notes.

    Getting to this state took two corrections worth recording. `POST /entries`
    silently ignores an `is_private` field, so the first version of this test
    asserted against a note that was never private. And privacy needs a vault:
    without one, `POST /entries/{id}/privacy` returns 409, not 200.
    """
    uploaded = _upload(ai_client)
    entry = ai_client.post(
        "/entries", json={"content": f"SECRET diary line ![i]({uploaded['url']})"}
    ).json()
    marked = ai_client.post(f"/entries/{entry['id']}/privacy", json={"private": True})
    assert marked.status_code == 200, marked.text
    assert marked.json()["is_private"] is True

    row = next(m for m in ai_client.get("/media").json() if m["url"] == uploaded["url"])
    assert [u["kind"] for u in row["used_by"]] == ["note"]
    assert row["used_by"][0]["label"] == "Private note"
    assert "SECRET" not in str(row["used_by"])


def test_the_gallery_reads_only_rows_that_could_name_a_file(ai_client):
    """Performance pass, 2026-10-03 (INBOX 441, item 6). `GET /media` built
    its "used in" map by loading every note, document and board object as a
    whole object and running a regex over each: 177 ms on 5,000 notes with no
    uploads at all. A row whose text has no `/media/` in it cannot name a file,
    so the scan asks the database for the rows that do (and for private notes,
    whose stored text is ciphertext and has to be opened to be read), and the
    answer is the same: this note is still found, and the statements say why
    the others are not loaded."""
    from sqlalchemy import event

    from tessellate.core import deps

    uploaded = _upload(ai_client)
    ai_client.post("/entries", json={"content": f"uses it ![i]({uploaded['url']})"})
    for i in range(5):
        ai_client.post("/entries", json={"content": f"a plain note {i}"})
    seen: list[str] = []

    def _record(_conn, _cursor, statement, *_args, **_kwargs):
        seen.append(statement)

    engine = deps.get_db().engine
    event.listen(engine, "before_cursor_execute", _record)
    try:
        rows = ai_client.get("/media").json()
    finally:
        event.remove(engine, "before_cursor_execute", _record)
    assert [u["kind"] for u in next(m for m in rows if m["url"] == uploaded["url"])["used_by"]] == ["note"]
    for table in ("entries", "documents", "whiteboard_objects"):
        scans = [s for s in seen if f"FROM {table} " in s and f"{table}.id" in s and "count(" not in s]
        assert scans, f"no scan of {table} seen"
        assert all("LIKE" in s for s in scans), scans


def test_an_upload_in_a_binned_note_is_not_orphaned(ai_client):
    # The bin restores a note with its pictures; L-ui-modernisation-74 found the check read live notes only.
    uploaded = _upload(ai_client)
    created = ai_client.post("/entries", json={"content": f"![img]({uploaded['url']})"}).json()
    binned = ai_client.delete(f"/entries/{created['id']}")
    assert binned.status_code < 300

    listed = ai_client.get("/media/orphans").json()
    assert not any(o["url"] == uploaded["url"] for o in listed["orphans"])


def test_an_upload_only_an_older_version_shows_is_not_orphaned(ai_client):
    # Restoring a revision brings its picture back, so the picture has to be there.
    uploaded = _upload(ai_client)
    created = ai_client.post("/entries", json={"content": f"before ![img]({uploaded['url']})"}).json()
    ai_client.put(f"/entries/{created['id']}", json={"content": "after, no picture"})

    listed = ai_client.get("/media/orphans").json()
    assert not any(o["url"] == uploaded["url"] for o in listed["orphans"])


def test_a_locked_private_document_blocks_deletion(ai_client, session):
    # A sealed column reads "" while locked; read as "no picture", its upload was an orphan.
    from tessellate.core import crypto
    from tessellate.core.database import Document

    vault.close()
    vault.set_key(crypto.new_dek())
    uploaded = _upload(ai_client, "doc-private.png")
    session.add(Document(title="Safe", content=f"![img]({uploaded['url']})", is_private=True))
    session.commit()
    vault.close()

    listed = ai_client.get("/media/orphans").json()
    assert listed["skipped_private"] is True
    result = ai_client.delete("/media/orphans").json()
    assert result["deleted"] == 0
    remaining = {row["url"] for row in ai_client.get("/media").json()}
    assert uploaded["url"] in remaining


def test_a_revision_that_will_not_open_is_skipped_not_fatal(ai_client, monkeypatch):
    """Source text: review (media_gc): a DecryptionError on one revision aborted
    the whole cleanup; it is skipped like a locked note and the pass goes on."""
    from tessellate.core import crypto, media_gc

    uploaded = _upload(ai_client)
    made = ai_client.post("/entries", json={"content": f"![p]({uploaded['url']})"}).json()
    ai_client.put(f"/entries/{made['id']}", json={"content": "No picture now."})
    monkeypatch.setattr(crypto, "is_encrypted", lambda stored: True)
    monkeypatch.setattr(vault, "key", lambda: b"k" * 32)

    def refuse(key, stored):  # noqa: ANN001, ARG001
        raise crypto.DecryptionError("wrong key")

    monkeypatch.setattr(crypto, "decrypt", refuse)
    from tessellate.core import deps

    with deps.get_db().session() as session:
        referenced, skipped = media_gc._referenced_filenames(session)
    assert skipped is True


def _private_board_picture(ai_client, session):
    """A picture used only on a private board: sealed object data, no private note."""
    from tessellate.core import crypto

    vault.close()
    vault.set_key(crypto.new_dek())
    uploaded = _upload(ai_client, "board-private.png")
    board = ai_client.post("/whiteboard/boards", json={"name": "Plan"}).json()["id"]
    made_private = ai_client.post(f"/entries/{board}/privacy", json={"private": True})
    assert made_private.status_code == 200
    placed = ai_client.post(
        "/whiteboard/objects",
        json={"board_id": board, "kind": "image", "x": 0, "y": 0, "width": 40, "height": 40, "data": {"url": uploaded["url"]}},
    )
    assert placed.status_code == 201, placed.text
    return uploaded


def test_a_locked_private_board_blocks_deletion(ai_client, session):
    # Its object's data reads "{}" while locked; read as "no picture", its upload was an orphan.
    uploaded = _private_board_picture(ai_client, session)
    # The board's own text is not what holds the picture back: leave it readable, so only the sealed object says "private".
    session.execute(text("UPDATE entries SET content = '# Plan' WHERE is_board = 1"))
    session.commit()
    vault.close()

    listed = ai_client.get("/media/orphans").json()
    assert listed["skipped_private"] is True
    result = ai_client.delete("/media/orphans").json()
    assert result["deleted"] == 0
    remaining = {row["url"] for row in ai_client.get("/media").json()}
    assert uploaded["url"] in remaining


def test_an_open_vault_sees_a_private_boards_picture_as_used(ai_client, session):
    uploaded = _private_board_picture(ai_client, session)
    listed = ai_client.get("/media/orphans").json()
    assert listed["skipped_private"] is False
    assert not any(o["url"] == uploaded["url"] for o in listed["orphans"])


# What a use is called and how many pictures it holds: a picture's own card is named after the one place that holds it
# (`pictureName`, picture-name.js), so a board has to say its title and a note that holds three pictures has to say so.


def _uses(ai_client, uploaded):
    return next(m for m in ai_client.get("/media").json() if m["url"] == uploaded["url"])["used_by"]


def test_a_board_that_uses_a_file_is_named_by_its_title(ai_client):
    on_it, behind_it = _upload(ai_client), _upload(ai_client, "wall.png")
    board = ai_client.post("/whiteboard/boards", json={"name": "Trip ideas", "type": "map"}).json()
    for content in ("One", "Two"):
        made = ai_client.post(
            "/whiteboard/objects",
            json={"kind": "topic", "board_id": board["id"], "data": {"content": content, "image": on_it["url"]}},
        )
        assert made.status_code == 201, made.text
    ai_client.put(f"/whiteboard/boards/{board['id']}", json={"background": {"image": behind_it["url"]}})

    use = {"kind": "board", "id": board["id"], "label": "Trip ideas", "pictures": 2}
    assert _uses(ai_client, on_it) == [use], "two topics on one board are one place"
    assert _uses(ai_client, behind_it) == [use]


def test_a_private_boards_title_is_withheld(ai_client):
    from tessellate.core import crypto

    vault.close()
    vault.set_key(crypto.new_dek())
    uploaded = _upload(ai_client)
    board = ai_client.post("/whiteboard/boards", json={"name": "Hidden plan", "type": "map"}).json()
    ai_client.put(f"/whiteboard/boards/{board['id']}", json={"background": {"image": uploaded["url"]}})
    made = ai_client.post(f"/entries/{board['id']}/privacy", json={"private": True})
    assert made.status_code == 200, made.text
    assert [use["label"] for use in _uses(ai_client, uploaded)] == ["Private board"]


def test_a_use_says_how_many_pictures_it_holds(ai_client):
    alone, first, second = (_upload(ai_client, f"{n}.png") for n in ("a", "b", "c"))
    ai_client.post("/entries", json={"content": f"# One\n![a]({alone['url']}) ![a]({alone['url']})"})
    both = ai_client.post("/entries", json={"content": f"# Two\n![b]({first['url']}) ![c]({second['url']})"}).json()
    kept = ai_client.post(
        f"/entries/{both['id']}/files", files={"file": ("d.png", b"\x89PNG\r\n\x1a\n", "image/png")}
    )
    assert kept.status_code in (200, 201), kept.text
    ai_client.post(f"/entries/{both['id']}/files", files={"file": ("e.txt", b"words", "text/plain")})

    assert [use["pictures"] for use in _uses(ai_client, alone)] == [1]
    assert [use["pictures"] for use in _uses(ai_client, first)] == [3], "the text file is no picture"
    listed = ai_client.get("/files/gallery").json()
    assert {row["original_name"]: row["used_by"][0]["pictures"] for row in listed} == {"d.png": 3, "e.txt": 3}
