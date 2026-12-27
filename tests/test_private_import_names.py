"""A private note's file name is its first words: neither the export nor the
importers leave it in the database or the log (review 2026-12-22)."""

import io
import logging
import time
import zipfile

import pytest
from sqlalchemy import select

from tessellate.core import deps, vault
from tessellate.entry import manager_wiki, private_tags
from tessellate.core.database import Entry

pytestmark = pytest.mark.usefixtures("open_vault")

WORDS = "zanzibar"
NAME = f"5-{WORDS}-is-where.md"
FILE = f"---\nprivate: true\ncreated: 2020-01-01T00:00:00\n---\n\n{WORDS} is where the money is\n"


def _upload(client, name=f"5-{WORDS}-is-where.md", text=FILE):
    return client.post("/import/markdown", files=[("files", (name, text, "text/markdown"))]).json()


def _paths(session):
    session.expire_all()
    return [p for p in session.scalars(select(Entry.source_path)).all() if p]


def test_the_export_names_a_private_note_without_its_words(client):
    for said in ("is where the money is", "is where the spare key is"):
        made = client.post("/entries", json={"content": f"{WORDS} {said}"}).json()
        client.post(f"/entries/{made['id']}/privacy", json={"private": True})
    with zipfile.ZipFile(io.BytesIO(client.get("/export/markdown").content)) as archive:
        names = archive.namelist()
    assert not [n for n in names if WORDS in n], names
    #: A plain name in a folder another app opens, each its own: "Private note.md", not the id it had before 2026-12-27.
    assert len({n for n in names if "/Private note" in n}) == 2, names


def test_an_uploaded_private_file_keeps_no_words_and_is_still_matched(client, session):
    assert _upload(client)["imported"] == 1
    assert _paths(session) and not [p for p in _paths(session) if WORDS in p], _paths(session)
    again = _upload(client, text=FILE.replace("2020-01-01", "2021-01-01"))
    assert (again["imported"], again["already"]) == (0, 1), again


def test_sealing_a_note_later_drops_the_words_from_its_path(client, session):
    plain = FILE.replace("private: true\n", "")
    _upload(client, text=plain)
    entry_id = session.scalars(select(Entry.id)).all()[0]
    client.post(f"/entries/{entry_id}/privacy", json={"private": True})
    assert not [p for p in _paths(session) if WORDS in p], _paths(session)
    assert _upload(client, text=plain)["imported"] == 0


def test_an_app_import_of_a_sealed_note_keeps_no_words(session):
    from tessellate.entry import app_import, manager_private, provenance

    entry = Entry(content="x", source_path=app_import.source_key("obsidian", f"{WORDS}.md"))
    session.add(entry)
    session.commit()
    manager_private.set_private(session, entry, True)
    session.commit()
    assert entry.source_path.startswith("obsidian:") and WORDS not in entry.source_path
    assert app_import._already_here(session, [app_import.source_key("obsidian", f"{WORDS}.md")])
    assert provenance.hidden_path(entry.source_path) == entry.source_path


@pytest.mark.parametrize("private_first", [True, False])
def test_the_path_comes_back_when_a_note_is_readable_again(client, session, private_first):
    _upload(client, text=FILE if private_first else FILE.replace("private: true\n", ""))
    entry_id = session.scalars(select(Entry.id)).all()[0]
    if not private_first:
        client.post(f"/entries/{entry_id}/privacy", json={"private": True})
    assert not [p for p in _paths(session) if WORDS in p], _paths(session)
    client.post(f"/entries/{entry_id}/privacy", json={"private": False})
    assert _paths(session) == [NAME]
    session.expire_all()
    assert manager_wiki.find_by_wiki_name(session, NAME.removesuffix(".md")).id == entry_id


def test_notes_sealed_before_this_keep_their_names_sealed_at_the_first_unlock(client, session):
    made = client.post("/entries", json={"content": "x"}).json()
    client.post(f"/entries/{made['id']}/privacy", json={"private": True})
    session.expire_all()
    session.get(Entry, made["id"]).source_path = f"Plans/{WORDS}.md"
    session.commit()
    private_tags.seal_legacy(session)
    assert not [p for p in _paths(session) if WORDS in p], _paths(session)
    private_tags.seal_legacy(session)
    client.post(f"/entries/{made['id']}/privacy", json={"private": False})
    assert _paths(session) == [f"Plans/{WORDS}.md"]


def _wait_for(caplog, words):
    for _ in range(100):
        if any(words in r.getMessage() for r in caplog.records):
            return
        time.sleep(0.05)


def test_a_locked_skip_is_logged_without_the_file_name(client, app_state, caplog):
    folder = deps.get_config().data_dir / "imports"
    folder.mkdir()
    (folder / f"{WORDS}.md").write_text(FILE, encoding="utf-8")
    vault.close()
    with caplog.at_level(logging.INFO):
        response = client.post("/import/directory", json={"path": str(folder)})
        assert response.status_code == 202
        _wait_for(caplog, "private note")
    assert [r for r in caplog.records if "private note" in r.getMessage()], caplog.text
    assert WORDS not in "".join(r.getMessage() for r in caplog.records if r.name == "tessellate.import")
