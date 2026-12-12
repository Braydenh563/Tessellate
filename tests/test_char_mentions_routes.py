"""Characterisation of routes_mentions._backlinks and link_mention (complexity seed L-world-class-916):
which sources count as links or as mentions, and every refusal the Link button can get."""

from __future__ import annotations

from tessellate.api import routes_mentions as rm


def _note(client, content, **extra):
    response = client.post("/entries", json={"content": content, **extra})
    assert response.status_code in (200, 201), response.text
    return response.json()


def _doc(client, title, content):
    response = client.post("/documents", json={"title": title, "content": content})
    assert response.status_code == 201, response.text
    return response.json()


def _private(session, note):
    from tessellate.core.database import Entry

    session.get(Entry, note["id"]).is_private = True
    session.commit()


def _back(client, entry):
    return client.get(f"/entries/{entry['id']}/backlinks").json()


def _link(client, target, kind, source_id, start, end):
    return client.post(
        f"/entries/{target['id']}/mentions/link", json={"kind": kind, "id": source_id, "start": start, "end": end}
    )


def test_a_note_with_no_usable_name_has_empty_backlinks(client):
    target = _note(client, "x" * 130)  # an opening line over 120 characters is no name
    assert _back(client, target) == {"name": "", "links": [], "mentions": []}


def test_a_typed_link_is_a_link_and_a_bare_name_is_a_mention(client):
    target = _note(client, "Alpine Garden\nbody")
    linker = _note(client, "see [[Alpine Garden]] today")
    namer = _note(client, "the Alpine Garden is lovely")
    out = _back(client, target)
    assert out["name"] == "Alpine Garden"
    assert [(r["kind"], r["id"]) for r in out["links"]] == [("note", linker["id"])]
    assert [(r["kind"], r["id"], r["linkable"]) for r in out["mentions"]] == [("note", namer["id"], True)]


def test_documents_count_as_sources_and_a_short_name_is_never_a_mention(client):
    target = _note(client, "Alpine Garden\nbody")
    doc = _doc(client, "Plans", "visit the Alpine Garden")
    out = _back(client, target)
    assert [(r["kind"], r["id"]) for r in out["mentions"]] == [("document", doc["id"])]
    short = _note(client, "Ox\nbody")
    _note(client, "the Ox is strong")
    assert _back(client, short)["mentions"] == []


def test_two_names_overlapping_in_one_sentence_give_one_mention(client):
    target = _note(client, "Alpine Garden\nbody", source_path="Alpine Garden.md")
    _note(client, "the Alpine Garden is lovely")
    assert len(_back(client, target)["mentions"]) == 1


def test_a_private_note_has_no_names(client, session):
    target = _note(client, "Secret Place\nbody")
    _private(session, target)
    _note(client, "the Secret Place is quiet")
    assert _back(client, target) == {"name": "", "links": [], "mentions": []}


def test_the_link_button_refusals(client):
    target = _note(client, "Alpine Garden\nbody")
    source = _note(client, "the Alpine Garden is lovely")
    assert _link(client, target, "note", 99999, 4, 17).status_code == 404
    assert _link(client, target, "document", 99999, 4, 17).status_code == 404
    assert _link(client, target, "note", target["id"], 0, 3).status_code == 400
    assert _link(client, target, "note", source["id"], 4, 8).status_code == 409  # not the note's name
    assert _link(client, target, "note", source["id"], 0, 999).status_code == 409  # moved since drawn
    assert _link(client, target, "note", source["id"], 5, 5).status_code == 409  # an empty range is stale


def test_a_private_source_cannot_be_linked_from_here(client, session):
    target = _note(client, "Alpine Garden\nbody")
    source = _note(client, "the Alpine Garden is lovely")
    _private(session, source)
    assert _link(client, target, "note", source["id"], 4, 17).status_code == 400


def test_an_archived_document_is_not_found(client, session):
    target = _note(client, "Alpine Garden\nbody")
    doc = _doc(client, "Plans", "visit the Alpine Garden")
    from datetime import UTC, datetime

    from tessellate.core.database import Document

    session.get(Document, doc["id"]).archived_at = datetime(2026, 1, 1, tzinfo=UTC)
    session.commit()
    status = _link(client, target, "document", doc["id"], 10, 23).status_code
    assert status == 404


def test_linking_a_mention_inside_an_existing_link_is_stale(client):
    target = _note(client, "Alpine Garden\nbody")
    source = _note(client, "see [[Alpine Garden]] there")
    assert _link(client, target, "note", source["id"], 6, 19).status_code == 409


def test_linking_rewrites_a_note_and_a_document_as_written(client):
    target = _note(client, "Alpine Garden\nbody")
    source = _note(client, "the alpine garden is lovely")
    out = _link(client, target, "note", source["id"], 4, 17)
    assert out.json() == {"linked": True, "kind": "note", "id": source["id"]}
    assert client.get(f"/entries/{source['id']}").json()["content"] == "the [[alpine garden]] is lovely"
    doc = _doc(client, "Plans", "visit the Alpine Garden")
    out = _link(client, target, "document", doc["id"], 10, 23)
    assert out.json() == {"linked": True, "kind": "document", "id": doc["id"]}
    assert client.get(f"/documents/{doc['id']}").json()["content"] == "visit the [[Alpine Garden]]"


def test_the_unsafe_reason_is_one_sentence():
    assert rm.LINK_UNSAFE_WHY.startswith("A name with a square bracket")
