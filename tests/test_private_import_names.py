"""A private note's file name is its first words: neither the export nor the
importers leave it in the database or the log (review 2026-12-22)."""

import io
import logging
import time
import zipfile

import pytest
from sqlalchemy import select

from tessellate.core import deps, vault
from tessellate.core.database import Entry

WORDS = "zanzibar"
FILE = f"---\nprivate: true\ncreated: 2020-01-01T00:00:00\n---\n\n{WORDS} is where the money is\n"


@pytest.fixture(autouse=True)
def open_vault(session):
    vault.close()
    vault.create(session, "test-passphrase")
    session.commit()
    yield
    vault.close()


def _upload(client, name=f"5-{WORDS}-is-where.md", text=FILE):
    return client.post("/import/markdown", files=[("files", (name, text, "text/markdown"))]).json()


def _paths(session):
    session.expire_all()
    return [p for p in session.scalars(select(Entry.source_path)).all() if p]


def test_the_export_names_a_private_note_without_its_words(client):
    made = client.post("/entries", json={"content": f"{WORDS} is where the money is"}).json()
    client.post(f"/entries/{made['id']}/privacy", json={"private": True})
    with zipfile.ZipFile(io.BytesIO(client.get("/export/markdown").content)) as archive:
        names = archive.namelist()
    assert not [n for n in names if WORDS in n], names
    assert [n for n in names if n.endswith(f"{made['id']}-private.md")], names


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


def test_notes_sealed_before_this_lose_their_names_at_start(session):
    from tessellate.entry import private_tags

    session.add(Entry(content="x", is_private=True, source_path=f"{WORDS}.md"))
    session.commit()
    assert private_tags.hide_sealed_paths(session) == 1
    assert not [p for p in _paths(session) if WORDS in p]
    assert private_tags.hide_sealed_paths(session) == 0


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
        assert client.post("/import/directory", json={"path": str(folder)}).status_code == 202
        _wait_for(caplog, "private note")
    assert [r for r in caplog.records if "private note" in r.getMessage()], caplog.text
    assert WORDS not in "".join(r.getMessage() for r in caplog.records if r.name == "tessellate.import")
