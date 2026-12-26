"""Contacts are found like every other item (the owner, 2026-12-22: "all app items and things
should be able to show in the matching records and be retrieved by the composer and ai"). A
private contact stays out of Find anything, the records, the links and the tools."""

from __future__ import annotations

import pytest

import tests._seed_r9_1109 as sd
from tessellate.ai.tools.everything import _list_everything
from tessellate.core.database import Bookmark
from tessellate.repo import contacts


@pytest.fixture()
def people(client, session, monkeypatch, unlocked_vault):
    sd.fix_clock(monkeypatch)
    open_ = contacts.create(session, name="Marek Nowak", description="Harbor master", details=[{"kind": "phone", "label": "", "value": "0412 555 019"}])
    hidden = contacts.create(session, name="Marek Hidden", description="Harbor secret", is_private=True)
    session.add(Bookmark(url="https://example.com/tides", title="Harbor tide tables"))
    session.commit()
    return {"open": open_.id, "hidden": hidden.id}


def _records(result: dict) -> set[tuple[str, int]]:
    metas = [e for e in result["events"] if e.get("type") == "meta"]
    return {(row.get("kind"), row["id"]) for row in (metas[-1].get("raw_results") or [])} if metas else set()


@pytest.mark.parametrize("question", ["contacts", "show my contacts", "what is Marek Nowak's phone number", "harbor master"])
def test_a_contact_is_a_matching_record_and_never_a_private_one(client, people, question):
    found = _records(sd.ask(client, question, notes_only=True))
    assert ("contact", people["open"]) in found, found
    assert ("contact", people["hidden"]) not in found


def test_find_anything_finds_a_contact_by_its_words(client, people):
    for query in ("marek", "harbor", "0412"):
        hits = client.get("/search", params={"q": query}).json()["hits"]
        ids = {hit["id"] for hit in hits if hit["kind"] == "contact"}
        assert {str(i) for i in ids} == {str(people["open"])}, (query, ids)


def test_the_lister_reads_contacts_and_bookmarks(client, people, session):
    rows = _list_everything(session, {"kind": "contacts"})
    assert [r["title"] for r in rows["items"]] == ["Marek Nowak"]
    rows = _list_everything(session, {"kind": "bookmark", "query": "tide"})
    assert [r["title"] for r in rows["items"]] == ["Harbor tide tables"]
