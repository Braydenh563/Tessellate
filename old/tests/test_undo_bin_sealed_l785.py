"""Runs the endpoints and reads the undo bin from disk: deleting a private note's file does not stash its readings in clear (L-general-785)."""

from __future__ import annotations

from tests.test_private_note_files_643 import CANARY_X, _attach, _note, _raw_attachment, signed_in  # noqa: F401

from tessellate.core import crypto, deps, vault


def _bin_text() -> str:
    folder = deps.get_config().data_dir / "undo-bin"
    return "\n".join(p.read_bytes().decode("utf-8", "ignore") for p in folder.rglob("*") if p.is_file())


def test_a_deleted_private_file_waits_in_the_bin_sealed_and_comes_back_readable(signed_in):  # noqa: F811
    entry = _note(signed_in, private=True)
    file_id = _attach(signed_in, entry, CANARY_X)
    from tessellate.core.database import Attachment

    with vault.acting_for(signed_in.token), deps.get_db().session() as session:  # what the reader keeps for a sealed row
        session.get(Attachment, file_id).ocr_text = "Lab result " + CANARY_X.decode()
        session.commit()
    assert crypto.is_encrypted(_raw_attachment(file_id)[0]), "the reading is sealed in the table"
    gone = signed_in.delete(f"/files/{file_id}")
    assert gone.status_code == 200, gone.text
    assert CANARY_X.decode() not in _bin_text()
    back = signed_in.post("/files/restore", json={"token": gone.json()["undo_token"]})
    assert back.status_code == 200, back.text
    from tessellate.core.database import Attachment

    with vault.acting_for(signed_in.token), deps.get_db().session() as session:
        assert CANARY_X.decode() in (session.get(Attachment, file_id).ocr_text or "")
