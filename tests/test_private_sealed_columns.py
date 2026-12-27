"""**Every text column is sealed with its private owner, or says here why it is not.** Words read out of a private
note's pictures, its properties, a private link's tags: each was found readable on disk. The last test fails when a
new text column is neither sealed nor listed."""

from __future__ import annotations

import pytest
from sqlalchemy import String, select
from sqlalchemy import text as sql
from sqlalchemy.types import TypeDecorator

from tessellate.core import database, reading_bin, vault
from tessellate.core.database import Bookmark, EntryProperty
from tessellate.core.database_base import Base
from tessellate.core.database_models_more import BinnedReading, PageRead
from tessellate.entry import private_once

PASSWORD = "correct horse battery"
WORDS = ("Quillfeather", "Larkspur", "Ashcombe", "Bracknell")


@pytest.fixture(autouse=True)
def signed_in(client):
    """Signed in, and the test's own thread reading with that session's key."""
    token = client.post("/auth/setup", json={"password": PASSWORD}).json()["token"]
    client.headers.update({"X-Auth-Token": token})
    with vault.acting_for(token):
        yield


def _note(client, content="A note", private=False, space="default"):
    made = client.post("/entries", json={"content": content, "private": private}, headers={"X-Workspace-ID": space})
    assert made.status_code in (200, 201), made.text
    return made.json()["id"]


def _attach(client, note):
    sent = client.post(f"/entries/{note}/files", files={"file": ("scan.txt", b"x", "text/plain")})
    assert sent.status_code == 201, sent.text
    return sent.json()["attachments"][0]["id"]


def _privacy(client, note, private):
    done = client.post(f"/entries/{note}/privacy", json={"private": private})
    assert done.status_code == 200, done.text


def _on_disk(session) -> list[str]:
    session.expire_all()
    tables = [r[0] for r in session.execute(sql("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"))]
    found = []
    for table in tables:
        for column in [r[1] for r in session.execute(sql(f'PRAGMA table_info("{table}")'))]:
            for word in WORDS:
                query = sql(f'SELECT 1 FROM "{table}" WHERE CAST("{column}" AS TEXT) LIKE :w LIMIT 1')
                if session.execute(query, {"w": f"%{word}%"}).first():
                    found.append(f"{table}.{column}: {word}")
    return found


def _read_pages(session, file_id):
    regions = '{"regions": [{"text": "Larkspur"}]}'
    session.add(PageRead(kind="attachment", source_id=file_id, page=0, text="Quillfeather", caption="Ashcombe", regions=regions))
    session.add(PageRead(kind="attachment", source_id=file_id, page=1, text="Bracknell", regions=regions))
    session.flush()
    assert reading_bin.bin_page(session, "attachment", file_id, 1)
    session.commit()


def test_readings_of_a_private_notes_files_are_sealed_and_come_back(client, session):
    note = _note(client)
    file_id = _attach(client, note)
    _read_pages(session, file_id)
    _privacy(client, note, True)
    assert not _on_disk(session)
    assert session.scalar(select(PageRead.text).where(PageRead.page == 0)) == "Quillfeather"
    _privacy(client, note, False)
    session.expire_all()
    raw = session.execute(sql("SELECT text FROM page_reads WHERE page = 0")).scalar()
    assert raw == "Quillfeather" and session.scalar(select(BinnedReading.text)) == "Bracknell"


def test_a_page_read_after_the_note_is_private_is_sealed_as_it_is_written(client, session):
    file_id = _attach(client, _note(client, private=True))
    _read_pages(session, file_id)
    assert not _on_disk(session)


def test_the_one_pass_seals_readings_already_on_disk(client, session):
    note = _note(client)
    file_id = _attach(client, note)
    _read_pages(session, file_id)
    #: As an earlier build left it: the note private, its readings plain.
    session.execute(sql("UPDATE entries SET is_private = 1 WHERE id = :id"), {"id": note})
    session.execute(sql("DELETE FROM audit_log WHERE entity_type = :mark"), {"mark": private_once.MARK[1]})
    session.commit()
    assert _on_disk(session)
    private_once.run(session)
    assert not [line for line in _on_disk(session) if line.startswith(("page_reads", "binned_readings"))]


def test_a_private_notes_properties_leave_the_property_table(client, session):
    space = client.post("/spaces", json={"name": "Later", "is_private": False}).json()["id"]
    note = _note(client, "---\ndoctor: Quillfeather\n---\nHello", space=space)
    assert session.scalar(select(EntryProperty.value)) == "Quillfeather"
    client.post("/private-spaces/unlock", json={"secret": PASSWORD})
    done = client.put(f"/spaces/{space}/private", json={"private": True})
    assert done.status_code == 200, done.text
    assert not _on_disk(session)
    assert not session.scalars(select(EntryProperty).where(EntryProperty.entry_id == note)).all()
    client.put(f"/spaces/{space}/private", json={"private": False, "keep_private": False})
    session.expire_all()
    assert session.scalar(select(EntryProperty.value)) == "Quillfeather"


def test_a_private_links_tags_and_group_are_sealed(client, session):
    space = client.post("/spaces", json={"name": "Quiet", "is_private": True}).json()["id"]
    client.post("/private-spaces/unlock", json={"secret": PASSWORD})
    body = {"url": "https://example.org/a", "tags": ["Larkspur"], "group_name": "Ashcombe"}
    made = client.post("/bookmarks", json=body, headers={"X-Workspace-ID": space})
    assert made.status_code in (200, 201), made.text
    assert not _on_disk(session)
    with database.impersonate_workspace(session, ""):
        mark = session.scalars(select(Bookmark)).one()
        assert (mark.tags, mark.group_name) == ("Larkspur", "Ashcombe")


#: Why a text column is not sealed. Every other one must be in `database._SEALED_COLUMNS`.
_APP = "the app's own words: a kind, state, key, id, model or colour, never a person's text"
_SHARED = "no private owner: it is a list the whole notebook shares"
_OWN = "sealed by its own path (note text, its history, link reasons, an answer held), not the flush hook"
_REMOVED = "rows are deleted or scrubbed when the note is made private"
_RUNS = "a run's words: sealed as the row is written when they quote a person"
_JOBS = "counts, the app's own reasons, stored file names and ids, or a chosen folder's path"
_WORDED = "written without a private item's words"
_SHELF = "kept for every space, in none of them"
_NUMBERS = "numbers or one of the app's own words, never typed ones"
PLAIN = {
    #: `clean_peaks` keeps numbers only (test_private_sealed_edges); `derived` is one of the app's own words.
    _NUMBERS: "recordings.peaks recordings.derived",
    _APP: """goal_links.kind contact_relations.kind activity_runs.run_id activity_runs.kind activity_runs.icon activity_runs.state ask_turns.raw_result_ids
        ask_turns.search_mode ask_turns.connected_ids ask_turns.workspace_id audit_log.action audit_log.entity_type
        audit_log.actor binned_readings.kind binned_readings.field binned_readings.reader binned_readings.model
        binned_readings.caption_model board_libraries.kind citation_styles.slug board_library_marks.key board_library_items.kind
        bookmarks.icon bookmarks.color bookmarks.workspace_id categories.colour categories.icon categories.auto_icon categories.workspace_id
        chunk_vectors.digest chunk_vectors.model_version document_vectors.digest document_vectors.model_version conversations.workspace_id embeddings_staged.model_version
        embeddings.model_version entities.kind entities.model entity_mentions.found_by goals.kind goals.target_date goals.term goals.repeat
        goals.period_start job_run_log.run_id job_run_log.kind job_run_log.origin job_run_log.outcome job_runs.kind
        job_runs.status jobs.kind jobs.state jobs.owner jobs.workspace_id night_runs.trigger night_runs.stopped_reason
        night_runs.model note_groups.workspace_id note_types.icon note_types.colour page_reads.kind page_reads.reader
        page_reads.model page_reads.caption_model recordings.mime recordings.filename recordings.state
        recordings.workspace_id relation_types.key relation_types.colour spaces.id spaces.icon stays_home.kind
        tensions.pair tensions.status tensions.model tensions.source user_preferences.source user_preferences.tier
        users.password_hash web_pages.url_key contacts.workspace_id documents.file_type documents.workspace_id
        entries.filing_state entries.client_key entries.colour entries.workspace_id media_uploads.filename
        media_uploads.caption_model media_uploads.vision_ocr_model media_uploads.workspace_id attachments.stored_name
        attachments.mime attachments.caption_model attachments.vision_ocr_model attachments.workspace_id
        derived_facts.kind derived_facts.model document_ai_edits.verb document_revisions.source entry_dates.precision
        entry_links.link_type entry_links.origin entry_links.workspace_id entry_opens.day note_scores.workspace_id
        promise_marks.key promise_marks.state reminders.priority reminders.recurring reminders.importance
        goals.workspace_id reminders.workspace_id reminders.kind reminders.skip_dates reminders.repeat_zone review_cards.key
        whiteboard_nodes.group_id whiteboard_nodes.client_key
        whiteboard_nodes.workspace_id whiteboard_objects.kind whiteboard_objects.group_id whiteboard_objects.client_key
        whiteboard_objects.workspace_id whiteboard_sketches.group_id whiteboard_sketches.client_key
        whiteboard_sketches.workspace_id""",
    _SHARED: """board_libraries.name citation_styles.title citation_styles.csl goals.title goals.history goal_items.text
        note_types.name relation_types.name relation_types.inverse spaces.name users.username
        user_preferences.content web_pages.url web_pages.title web_pages.domain web_pages.text""",
    _OWN: "entries.content entry_revisions.content entry_links.reason entries.source_path ask_turns.sealed_answer conversations.sealed_title",
    _REMOVED: """entry_properties.key entry_properties.value entry_dates.phrase derived_facts.text
        derived_facts.original_text derived_facts.payload tensions.reason entities.name""",
    #: `quotes` or an agent run seals them (test_private_run_history_3094); any other run's words are the app's own.
    _RUNS: """job_run_log.title job_run_log.label job_run_log.detail job_run_log.lines activity_runs.name
        activity_runs.detail activity_runs.steps""",
    _JOBS: """job_run_log.why job_runs.result job_runs.error jobs.name jobs.payload jobs.dedupe_key jobs.result jobs.error""",
    #: A private item's line says "a private note" (`core/event_words.py`), and a typed question goes in sealed.
    _WORDED: "audit_log.detail",
    #: A drawing's own library outside any space, as `board_libraries.name`.
    _SHELF: "board_library_items.name",
}


def test_every_text_column_is_sealed_or_says_why_not():
    listed = [name for names in PLAIN.values() for name in names.split()]
    assert len(listed) == len(set(listed)), "a column is listed twice"
    sealed = {f"{model.__tablename__}.{name}" for model, names in database._SEALED_COLUMNS.items() for name in names}
    every = set()
    for table in Base.metadata.sorted_tables:
        for column in table.columns:
            kind = column.type.impl if isinstance(column.type, TypeDecorator) else column.type
            if isinstance(kind, String) or kind is String:
                every.add(f"{table.name}.{column.name}")
    assert not every - sealed - set(listed), "seal these, or list them with a reason"
    assert not set(listed) - (every - sealed), "listed, but sealed or gone"
    #: A sealed name must be a column that encrypts.
    from tessellate.core.database_base import SealedText

    for model, names in database._SEALED_COLUMNS.items():
        for name in names:
            assert isinstance(model.__table__.columns[name].type, SealedText), f"{model.__tablename__}.{name}"

