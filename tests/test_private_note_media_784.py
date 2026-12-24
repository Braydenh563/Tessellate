"""L-general-784: a picture a private note embeds is sealed like the note.

L-general-643 sealed a private note's attachments, but a picture pasted into
its text is a `/media` upload, shared by filename between notes, and its bytes
in `media/` and its text columns (name, OCR, caption, vision reading) stayed
in clear. Each test plants a canary in the picture's bytes and caption and
scans `media/` and every row of the database for it in clear.
"""

from __future__ import annotations

import sqlite3

import pytest

from tessellate.core import crypto, deps, sealed_files, vault

PASSWORD = "first-pass"
#: Plain bytes that must never reach the disk in clear: canaries, not credentials.
CANARY = b"CANARYMEDIAZ"
PICTURE = b"\x89PNG\r\n\x1a\n" + CANARY


@pytest.fixture()
def signed_in(client):
    token = client.post("/auth/setup", json={"password": PASSWORD}).json()["token"]
    client.headers.update({"X-Auth-Token": token})
    client.token = token
    return client


def _upload(client) -> tuple[int, str]:
    got = client.post("/media/upload", files={"file": ("shot.png", PICTURE, "image/png")})
    assert got.status_code == 200, got.text
    body = got.json()
    captioned = client.post(f"/media/{body['id']}/caption", json={"text": "Caption " + CANARY.decode()})
    assert captioned.status_code == 200, captioned.text
    return body["id"], body["url"].rsplit("/", 1)[1]


def _note(client, name: str, private: bool) -> int:
    entry = client.post("/entries", json={"content": f"lab visit ![shot](/media/{name})"}).json()
    if private:
        _privacy(client, entry["id"], True)
    return entry["id"]


def _privacy(client, entry_id: int, private: bool) -> None:
    made = client.post(f"/entries/{entry_id}/privacy", json={"private": private})
    assert made.status_code == 200, made.text
    assert made.json()["is_private"] is private


def _db_rows() -> str:
    conn = sqlite3.connect(deps.get_config().db_path)
    try:
        return "\n".join(conn.iterdump())
    finally:
        conn.close()


def _media_hits() -> list[str]:
    folder = deps.get_config().data_dir / "media"
    return [p.name for p in folder.rglob("*") if p.is_file() and CANARY in p.read_bytes()]


def _raw(upload_id: int) -> tuple:
    conn = sqlite3.connect(deps.get_config().db_path)
    try:
        return conn.execute(
            "SELECT caption, original_name, in_private_note FROM media_uploads WHERE id = ?", (upload_id,)
        ).fetchone()
    finally:
        conn.close()


def _sealed(name: str) -> bool:
    return sealed_files.is_sealed(deps.get_config().data_dir / "media" / name)


def _assert_sealed(client, upload_id: int, name: str) -> None:
    assert _media_hits() == []
    assert CANARY.decode() not in _db_rows()
    caption, original_name, _flag = _raw(upload_id)
    assert crypto.is_encrypted(caption) and crypto.is_encrypted(original_name)
    #: Still opens for the person holding the key.
    served = client.get(f"/media/{name}")
    assert served.content == PICTURE
    meta = client.get(f"/media/meta/{name}")
    assert CANARY.decode() in meta.json()["caption"]


def _assert_plain(upload_id: int, name: str) -> None:
    assert not _sealed(name)
    assert _media_hits() == [name]
    caption, original_name, flag = _raw(upload_id)
    assert caption == "Caption " + CANARY.decode() and original_name == "shot.png"
    assert not flag


def test_a_note_made_private_seals_its_picture_and_made_public_opens_it(signed_in):
    client = signed_in
    upload_id, name = _upload(client)
    entry_id = _note(client, name, private=False)
    _assert_plain(upload_id, name)

    _privacy(client, entry_id, True)
    _assert_sealed(client, upload_id, name)

    _privacy(client, entry_id, False)
    _assert_plain(upload_id, name)


def test_a_picture_pasted_into_a_private_note_lands_sealed(signed_in):
    client = signed_in
    entry_id = _note(client, "nothing.png", private=True)
    upload_id, name = _upload(client)
    edited = client.put(f"/entries/{entry_id}", json={"content": f"lab ![shot](/media/{name})"})
    assert edited.status_code == 200, edited.text
    _assert_sealed(client, upload_id, name)

    #: A caption written while it is sealed goes in sealed.
    client.post(f"/media/{upload_id}/caption", json={"text": "New " + CANARY.decode()})
    assert crypto.is_encrypted(_raw(upload_id)[0])

    #: Edited out of the only private note that embeds it: plain again.
    client.put(f"/entries/{entry_id}", json={"content": "lab, no picture"})
    assert not _sealed(name)
    assert _raw(upload_id)[0] == "New " + CANARY.decode()


def test_a_shared_picture_stays_sealed_while_any_private_note_embeds_it(signed_in):
    client = signed_in
    upload_id, name = _upload(client)
    public_id = _note(client, name, private=False)
    first = _note(client, name, private=True)
    second = _note(client, name, private=True)
    _assert_sealed(client, upload_id, name)
    #: The public note still shows it while the key is loaded.
    served = client.get(f"/media/{name}")
    assert served.status_code == 200

    _privacy(client, first, False)
    _assert_sealed(client, upload_id, name)  # the second still embeds it

    _privacy(client, second, False)
    _assert_plain(upload_id, name)
    assert public_id


def test_a_purged_private_note_releases_its_picture(signed_in):
    client = signed_in
    upload_id, name = _upload(client)
    _note(client, name, private=False)
    entry_id = _note(client, name, private=True)
    assert _sealed(name)
    binned = client.delete(f"/entries/{entry_id}")
    assert binned.status_code == 200
    assert _sealed(name), "a binned note keeps its picture sealed: the bin restores it"
    purged = client.delete(f"/entries/{entry_id}/purge")
    assert purged.status_code == 200, purged.text
    _assert_plain(upload_id, name)


def test_a_locked_vault_refuses_a_sealed_picture(signed_in):
    client = signed_in
    _upload_id, name = _upload(client)
    _note(client, name, private=True)
    client.post("/auth/lock")
    vault.close()
    reply = client.get(f"/media/{name}")
    assert reply.status_code in (401, 409, 423)
    assert CANARY not in reply.content


def test_pictures_an_older_version_left_plain_are_swept_at_unlock(signed_in):
    """Existing data: a picture flagged as a private note's, with plain bytes
    and plain text, is sealed by the sweep the next grant runs."""
    from tessellate.entry import private_files

    client = signed_in
    upload_id, name = _upload(client)
    _note(client, name, private=True)
    path = deps.get_config().data_dir / "media" / name
    with vault.request_scope(client.token):
        sealed_files.unseal(path)
    conn = sqlite3.connect(deps.get_config().db_path)
    conn.execute("UPDATE media_uploads SET caption = ? WHERE id = ?", ("Caption " + CANARY.decode(), upload_id))
    conn.commit()
    conn.close()
    assert _media_hits()

    with vault.request_scope(client.token):
        assert private_files.seal_legacy() == 1
        assert private_files.seal_legacy() == 0  # idempotent
    _assert_sealed(client, upload_id, name)


# --- review of 3d5571e5: the readers, the sweep, the surfaces ------------------


def _vision(client, reply: str = "model words"):
    from tests.fakes import FakeOllama

    fake = FakeOllama(running=True)
    fake.capabilities_declared = ["vision"]
    fake.librarian_reply = reply
    deps.override_ai(ollama=fake)
    return fake


def _sealed_picture(client):
    upload_id, name = _upload(client)
    _note(client, name, private=True)
    assert _sealed(name)
    return upload_id, name, deps.get_config().data_dir / "media" / name


def _flag_in_sql(upload_id: int) -> None:
    conn = sqlite3.connect(deps.get_config().db_path)
    conn.execute("UPDATE media_uploads SET in_private_note = 1 WHERE id = ?", (upload_id,))
    conn.commit()
    conn.close()


@pytest.mark.parametrize("which", ["caption", "vision"])
def test_a_reader_leaves_a_sealed_picture_alone_with_no_key(signed_in, which):
    """The background has no key: the model is not run on ciphertext, nothing
    raises, and the job is recorded as skipped, not failed."""
    from tessellate.ai import captioning, vision_ocr
    from tessellate.core import taskhistory

    upload_id, _name, path = _sealed_picture(signed_in)
    fake = _vision(signed_in)
    taskhistory.clear()
    assert vault.key() is None
    run = captioning.caption_and_store if which == "caption" else vision_ocr.vision_ocr_and_store
    assert run(upload_id, path, force=True) is None
    assert fake.chat_calls == []
    assert all(entry["outcome"] != "failed" for entry in taskhistory.recent())
    assert _media_hits() == []


@pytest.mark.parametrize("which", ["caption", "vision"])
def test_a_picture_flagged_while_the_model_ran_is_not_a_failed_job(signed_in, which, monkeypatch):
    from tessellate.ai import captioning, vision_ocr
    from tessellate.core import taskhistory

    upload_id, name = _upload(signed_in)
    path = deps.get_config().data_dir / "media" / name
    _vision(signed_in)
    module, attr = (captioning, "caption_text") if which == "caption" else (vision_ocr, "vision_ocr_text")
    real = getattr(module, attr)

    def flagged_midway(*args, **kwargs):
        text = real(*args, **kwargs)
        _flag_in_sql(upload_id)
        return text

    monkeypatch.setattr(module, attr, flagged_midway)
    taskhistory.clear()
    run = captioning.caption_and_store if which == "caption" else vision_ocr.vision_ocr_and_store
    assert run(upload_id, path, force=True) is None  # no SealedWriteRefused
    assert all(entry["outcome"] != "failed" for entry in taskhistory.recent())
    #: Nothing the model said reached the row in clear.
    conn = sqlite3.connect(deps.get_config().db_path)
    try:
        assert "model words" not in "\n".join(conn.iterdump())
    finally:
        conn.close()


def test_a_picture_flagged_while_the_model_ran_is_written_sealed_with_a_key(signed_in, monkeypatch):
    from tessellate.ai import captioning

    upload_id, name = _upload(signed_in)
    path = deps.get_config().data_dir / "media" / name
    _vision(signed_in)
    real = captioning.caption_text

    def flagged_midway(*args, **kwargs):
        text = real(*args, **kwargs)
        _flag_in_sql(upload_id)
        return text

    monkeypatch.setattr(captioning, "caption_text", flagged_midway)
    with vault.request_scope(signed_in.token):
        assert captioning.caption_and_store(upload_id, path, force=True) == "model words"
    assert crypto.is_encrypted(_raw(upload_id)[0])
    assert "model words" not in _db_rows()


def test_the_document_reader_does_not_fail_on_a_private_notes_file(signed_in):
    from tessellate.ai import docreader

    entry_id = _note(signed_in, "nothing.png", private=True)
    got = signed_in.post(
        f"/entries/{entry_id}/files", files={"file": ("memo.txt", b"CANARYMEDIAZ words", "text/plain")}
    )
    assert got.status_code == 201, got.text
    attachment_id = got.json()["attachments"][-1]["id"]
    _vision(signed_in)
    assert vault.key() is None
    docreader.read_document_and_store(attachment_id)  # raises nothing, writes nothing plain
    conn = sqlite3.connect(deps.get_config().db_path)
    try:
        assert CANARY.decode() not in "\n".join(conn.iterdump())
    finally:
        conn.close()


def test_the_grant_sweep_opens_a_sealed_file_whose_row_is_no_longer_flagged(signed_in):
    """A crash between the commit that cleared the flag and the file's write
    back left it sealed under a plain row for good."""
    from tessellate.entry import private_files

    upload_id, name, path = _sealed_picture(signed_in)
    conn = sqlite3.connect(deps.get_config().db_path)
    conn.execute(
        "UPDATE media_uploads SET in_private_note = 0, caption = ?, original_name = ? WHERE id = ?",
        ("Caption " + CANARY.decode(), "shot.png", upload_id),
    )
    conn.execute("DELETE FROM entries")  # what cleared the flag: no private note shows it any more
    conn.commit()
    conn.close()
    assert sealed_files.is_sealed(path)
    with vault.request_scope(signed_in.token):
        assert private_files.seal_legacy() == 1
        assert private_files.seal_legacy() == 0
    _assert_plain(upload_id, name)


def test_the_sweep_leaves_a_sealed_file_its_space_still_wants_sealed(signed_in):
    """Only a file nothing wants sealed is opened: a private note's stays."""
    from tessellate.entry import private_files

    upload_id, name, path = _sealed_picture(signed_in)
    with vault.request_scope(signed_in.token):
        assert private_files.seal_legacy() == 0
    assert sealed_files.is_sealed(path)


def test_chat_attach_does_not_hand_a_locked_picture_to_the_model(signed_in):
    from tessellate.api import chat_attach

    upload_id, _name, _path = _sealed_picture(signed_in)
    with deps.get_db().session() as session:
        found = chat_attach._attached_media_files(session, [upload_id])
        assert vault.key() is None
    blob = repr(found)
    assert CANARY.decode() not in blob and "Caption" not in blob


def test_the_library_list_gives_no_locked_reading(signed_in):
    _sealed_picture(signed_in)
    signed_in.post("/auth/lock")
    vault.close()
    listed = signed_in.get("/media")
    body = listed.text
    assert CANARY.decode() not in body


def test_the_pdf_reader_is_not_run_on_a_private_file(signed_in, monkeypatch):
    from tessellate.ai import vision_ocr
    from tessellate.core import taskhistory

    upload_id, _name, path = _sealed_picture(signed_in)
    calls = []
    monkeypatch.setattr(vision_ocr, "pdf_reader_or_none", lambda: (lambda p: calls.append(p) or "text"))
    taskhistory.clear()
    assert vision_ocr.pdf_vision_ocr_and_store(upload_id, path, force=True) is None
    assert calls == []
    assert all(entry["outcome"] != "failed" for entry in taskhistory.recent())


# --- L-general-793: release on edit, purge ordering, a crash before the file is settled ----


def test_an_edit_releases_only_the_picture_whose_last_private_reference_it_removed(signed_in):
    client = signed_in
    kept_id, kept = _upload(client)
    gone_id, gone = _upload(client)
    entry_id = client.post("/entries", json={"content": f"![a](/media/{kept}) ![b](/media/{gone})"}).json()["id"]
    _privacy(client, entry_id, True)
    other = _note(client, kept, private=True)
    assert _sealed(kept) and _sealed(gone)

    edited = client.put(f"/entries/{entry_id}", json={"content": "no pictures now"})
    assert edited.status_code == 200, edited.text
    _assert_plain(gone_id, gone)  # nothing private embeds it any more
    assert _sealed(kept), "another private note still embeds it"
    assert _raw(kept_id)[2]
    assert other


def test_purge_scans_after_the_rows_are_gone_and_names_the_pictures_before(signed_in, monkeypatch):
    """`_hard_delete` reads the note's pictures while its text is still there,
    and releases them only once the row is deleted: a scan that still saw the
    purged note would keep the picture sealed for good."""
    from tessellate.entry import private_files

    client = signed_in
    upload_id, name = _upload(client)
    entry_id = _note(client, name, private=True)
    seen: dict = {}
    real = private_files.release_media

    def watching(session, names, skip=None):
        seen["names"] = set(names)
        seen["row_left"] = session.connection().exec_driver_sql(
            "SELECT COUNT(*) FROM entries WHERE id = ?", (entry_id,)
        ).scalar()
        return real(session, names, skip)

    monkeypatch.setattr(private_files, "release_media", watching)
    client.delete(f"/entries/{entry_id}")
    seen.clear()  # the bin's own call, if any
    purged = client.delete(f"/entries/{entry_id}/purge")
    assert purged.status_code == 200
    assert seen["names"] == {name}
    assert seen["row_left"] == 0
    _assert_plain(upload_id, name)


def _crash_in_settle(monkeypatch):
    from tessellate.entry import private_files

    def crash(bind, ids):
        raise RuntimeError("the process died after the commit")

    monkeypatch.setattr(private_files, "_settle", crash)


def test_a_crash_after_the_commit_that_made_a_note_ordinary_is_settled_by_the_next_run(signed_in, monkeypatch):
    from tessellate.entry import private_files

    client = signed_in
    upload_id, name = _upload(client)
    entry_id = _note(client, name, private=True)
    with monkeypatch.context() as crashing:
        _crash_in_settle(crashing)
        with pytest.raises(RuntimeError):
            client.post(f"/entries/{entry_id}/privacy", json={"private": False})
    # Committed: the row is plain, the file still sealed (never plain under a private row).
    assert _sealed(name)
    assert _media_hits() == []
    with vault.request_scope(client.token):
        assert private_files.seal_legacy() == 1
    _assert_plain(upload_id, name)


def test_a_crash_after_the_commit_that_made_a_note_private_leaves_no_clear_picture(signed_in, monkeypatch):
    from tessellate.entry import private_files

    client = signed_in
    upload_id, name = _upload(client)
    entry_id = _note(client, name, private=False)
    with monkeypatch.context() as crashing:
        _crash_in_settle(crashing)
        with pytest.raises(RuntimeError):
            client.post(f"/entries/{entry_id}/privacy", json={"private": True})
    #: The row text is sealed in the transaction; the bytes follow the commit.
    assert crypto.is_encrypted(_raw(upload_id)[0])
    with vault.request_scope(client.token):
        private_files.seal_legacy()
    _assert_sealed(client, upload_id, name)


# --- L-general-794: a note stored sealed before it is private, the sweep's budget --------


def test_a_note_already_stored_sealed_seals_its_picture_when_made_private(signed_in):
    """`set_private` skipped the embed when the text was already ciphertext (a
    space that seals its notes, a flip that died after the text step), so the
    picture stayed plain and unflagged under a private note."""
    client = signed_in
    upload_id, name = _upload(client)
    entry_id = _note(client, name, private=False)
    with vault.request_scope(client.token):
        sealed_text = crypto.encrypt(vault.key(), f"lab visit ![shot](/media/{name})")
    conn = sqlite3.connect(deps.get_config().db_path)
    conn.execute("UPDATE entries SET content = ? WHERE id = ?", (sealed_text, entry_id))
    conn.commit()
    conn.close()
    _assert_plain(upload_id, name)

    _privacy(client, entry_id, True)
    _assert_sealed(client, upload_id, name)
    assert _raw(upload_id)[2]


def _many_files(count: int) -> None:
    from tessellate.core.database import Attachment, Entry
    from tessellate.core.database_models_more import MediaUpload

    root = deps.get_config().data_dir
    (root / "uploads").mkdir(exist_ok=True)
    (root / "media").mkdir(exist_ok=True)
    with deps.get_db().session() as session:
        note = Entry(content="public")
        session.add(note)
        session.flush()
        for i in range(count):
            (root / "uploads" / f"a{i}.bin").write_bytes(b"x" * 64)
            (root / "media" / f"p{i}.png").write_bytes(b"\x89PNG" + b"y" * 64)
            session.add(Attachment(entry_id=note.id, filename=f"a{i}.bin", stored_name=f"a{i}.bin"))
            session.add(MediaUpload(filename=f"p{i}.png", original_name=f"p{i}.png"))
        session.commit()


def test_the_stale_seal_scan_costs_a_bounded_slice_of_a_big_notebook(signed_in, monkeypatch):
    """L-general-794: 2000 attachments and 2000 pictures cost about 110 ms of
    CPU to scan whole on every unlock; a slice is bounded and the slices
    together cover the notebook, so a stale file is still found."""
    from tessellate.entry import private_files
    from tests._clock import cpu_time

    _many_files(2000)
    stale_path = deps.get_config().data_dir / "media" / "p1900.png"

    def cheapest(session) -> float:
        # Best of three, each from the start: the cost of one pass, not the runner's noise.
        took = []
        for _ in range(3):
            private_files._cursor.clear()
            with cpu_time() as cpu:
                private_files._stale_sealed(session)
            took.append(cpu.took)
        return min(took)

    with vault.request_scope(signed_in.token):
        sealed_files.seal(stale_path)  # sealed under a row nothing wants sealed
        with deps.get_db().session() as session:
            # Measured against the whole scan on the same machine, so a slow runner moves both
            # (a fixed 60 ms read 73 ms on CI): a slice is a quarter of the rows, held under half.
            with monkeypatch.context() as m:
                m.setattr(private_files, "_SLICE", 10**9)
                whole = cheapest(session)
            part = cheapest(session)
            assert part < whole * 0.5, (part, whole)
            private_files._cursor.clear()
            found = set(private_files._stale_sealed(session))
            for _ in range(10):
                found |= private_files._stale_sealed(session)
    private_files._cursor.clear()
    assert any(kind == "media" for kind, _id in found)


def test_a_note_sealed_under_another_key_still_goes_private(signed_in):
    """Review of 12e3826e: the picture step decrypted the stored text, so a note
    whose ciphertext this key does not open could no longer be made private."""
    client = signed_in
    entry_id = _note(client, "", private=False)
    foreign = crypto.encrypt(bytes(32), "sealed elsewhere")
    conn = sqlite3.connect(deps.get_config().db_path)
    conn.execute("UPDATE entries SET content = ? WHERE id = ?", (foreign, entry_id))
    conn.commit()
    conn.close()
    _privacy(client, entry_id, True)


def test_the_scan_starts_again_at_a_stale_file_it_found(signed_in):
    """Review of 12e3826e: a stale file is settled after the commit; if that
    fails, the next unlock starts at it instead of waiting for the wrap."""
    from tessellate.entry import private_files

    _many_files(1200)
    stale_path = deps.get_config().data_dir / "media" / "p100.png"
    try:
        with vault.request_scope(signed_in.token):
            sealed_files.seal(stale_path)
            with deps.get_db().session() as session:
                first = private_files._stale_sealed(session)
                again = private_files._stale_sealed(session)
        assert any(kind == "media" for kind, _id in first)
        assert any(kind == "media" for kind, _id in again)
    finally:
        private_files._cursor.clear()
