"""A new file goes again when its row does not save (L-general-3829).

The clean-up counts rows, so a file with no row was never counted and never removed.
"""

from __future__ import annotations

import sqlalchemy
import pytest
from sqlalchemy.orm import Session

from tessellate.core import deps, file_drop

PNG = b"\x89PNG\r\n\x1a\n" + b"\0" * 60


@pytest.fixture
def failing(monkeypatch):
    """`failing(n)`: from now the nth commit fails, as a locked database's does, in its flush."""
    real = Session.commit

    def arm(nth: int = 1):
        left = [nth]

        def commit(self):
            left[0] -= 1
            if left[0] == 0:
                raise sqlalchemy.exc.OperationalError("commit", {}, Exception("database is locked"))
            return real(self)

        monkeypatch.setattr(Session, "commit", commit)
        return lambda: monkeypatch.setattr(Session, "commit", real)

    return arm


def _files(name: str) -> list[str]:
    folder = deps.get_config().data_dir / name
    return sorted(p.name for p in folder.iterdir()) if folder.is_dir() else []


def _post(client, url, **data):
    try:
        return client.post(url, files={"file": ("a.png", PNG, "image/png")}, data=data).status_code
    except sqlalchemy.exc.OperationalError:
        return 500


def test_a_library_upload_whose_row_fails_leaves_no_file(client, failing):
    before = _files("media")
    mend = failing()
    assert _post(client, "/media/upload") >= 500
    mend()
    assert _files("media") == before
    assert _post(client, "/media/upload") == 200
    assert len(_files("media")) == len(before) + 1


def test_a_note_file_whose_row_fails_leaves_no_file(client, failing):
    note = client.post("/entries", json={"content": "a note", "category": "General"}).json()["id"]
    before = _files("uploads")
    mend = failing()
    assert _post(client, f"/entries/{note}/files") >= 500
    mend()
    assert _files("uploads") == before


def test_an_undo_that_fails_can_be_tried_again(client, failing):
    made = client.post("/media/upload", files={"file": ("a.png", PNG, "image/png")}).json()
    name = made["url"].rsplit("/", 1)[-1]
    token = client.delete(f"/media/{made['id']}").json()["undo_token"]
    assert name not in _files("media")
    mend = failing()
    try:
        refused = client.post("/media/restore", json={"token": token})
        assert refused.status_code >= 500
    except sqlalchemy.exc.OperationalError:
        pass  # the test client hands the failure on instead of answering 500
    mend()
    assert name not in _files("media")
    restored = client.post("/media/restore", json={"token": token})
    assert restored.status_code == 200
    shown = client.get(made["url"])
    assert shown.content == PNG


@pytest.mark.parametrize("end", ["commit", "rollback", "close", "savepoint undone", "savepoint kept", "savepoint kept, whole undone"])
def test_the_file_follows_its_transaction(client, tmp_path, end):
    path = tmp_path / "new.png"
    session = deps.get_db().session()
    session.execute(sqlalchemy.text("select 1"))
    inner = session.begin_nested() if "savepoint" in end else None
    path.write_bytes(PNG)
    file_drop.unless_committed(session, path)
    if end == "savepoint undone":
        inner.rollback()
        assert not path.exists()
    elif inner is not None:
        inner.commit()
        assert path.exists()
    if end in ("rollback", "savepoint kept, whole undone"):
        session.rollback()
    elif end != "close":
        session.commit()
    session.close()
    assert path.exists() is (end in ("commit", "savepoint kept"))
    session.close()
    assert path.exists() is (end in ("commit", "savepoint kept"))
