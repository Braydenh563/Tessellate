"""L-general-792 (rest): a private space's file seal and a kept recording's seal take the
`private_files._settling` lock the sweep and the request path share, so a sweep that read
a row before a space-privacy commit cannot write a plain file after it."""

from __future__ import annotations

import threading
from types import SimpleNamespace

from tessellate.api import routes_captions
from tessellate.core import deps, sealed_files, vault
from tessellate.core.database import MediaUpload
from tessellate.entry import private_files, private_space
from tests.test_private_note_media_784 import _upload, signed_in  # noqa: F401


def _lock_free_for_another_thread() -> bool:
    got: list[bool] = []

    def probe() -> None:
        ok = private_files._settling.acquire(blocking=False)
        got.append(ok)
        if ok:
            private_files._settling.release()

    thread = threading.Thread(target=probe)
    thread.start()
    thread.join(2)
    return got == [True]


def _watch(monkeypatch, name: str) -> list[bool]:
    real = getattr(sealed_files, name)
    free: list[bool] = []

    def spy(path):  # noqa: ANN001, ANN202
        free.append(_lock_free_for_another_thread())
        return real(path)

    monkeypatch.setattr(sealed_files, name, spy)
    return free


def test_a_space_seal_and_unseal_of_files_hold_the_settling_lock(signed_in, monkeypatch):  # noqa: F811
    client = signed_in
    upload_id, _name = _upload(client)
    sealed, plain = _watch(monkeypatch, "seal"), _watch(monkeypatch, "unseal")
    with vault.acting_for(client.token), deps.get_db().session() as session:
        row = session.get(MediaUpload, upload_id)
        private_space._seal_files([row], True)
        private_space._seal_files([row], False)
    assert sealed == [False] and plain == [False]


def test_a_kept_recordings_seal_holds_the_settling_lock(signed_in, monkeypatch):  # noqa: F811
    seen = _watch(monkeypatch, "seal")
    monkeypatch.setattr(sealed_files, "wanted", lambda db, workspace_id: True)
    routes_captions._seal_if_private(None, SimpleNamespace(workspace_id=None), deps.get_config().data_dir / "x.wav")
    assert seen == [False]


def test_settling_is_never_waited_for_inside_the_write_transaction_796(signed_in, tmp_path):  # noqa: F811
    """L-general-796: every holder of `_settling` only reads the DB (WAL readers do not wait for
    the writer) and does file I/O, so write-lock -> `_settling` is the only order there is. Two
    threads: A holds the SQLite write lock and enters `_seal_if_private` / `_seal_files`; B sits in
    `_settle` (the sweep's and after-commit holder) over and over. A hang is a deadlock."""
    client = signed_in
    upload_id, _name = _upload(client)
    db = deps.get_db()
    barrier = threading.Barrier(2, timeout=10)
    errors: list[Exception] = []
    done = threading.Event()

    def writer() -> None:
        try:
            with vault.acting_for(client.token), db.session() as session:
                session.connection().exec_driver_sql("BEGIN IMMEDIATE")  # the write lock, held to the end
                row = session.get(MediaUpload, upload_id)
                barrier.wait()
                for _ in range(40):
                    routes_captions._seal_if_private(session, row, tmp_path / "none.wav")
                    private_space._seal_files([row], False)
                session.rollback()
        except Exception as exc:  # noqa: BLE001 (a worker thread: reported to the main thread, which fails the test)
            errors.append(exc)
        finally:
            done.set()

    def settler() -> None:
        try:
            barrier.wait()
            while not done.is_set():
                private_files._settle(db.engine, {("media", upload_id)})
        except Exception as exc:  # noqa: BLE001 (a worker thread: reported to the main thread, which fails the test)
            errors.append(exc)

    threads = [threading.Thread(target=writer, daemon=True), threading.Thread(target=settler, daemon=True)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(10)
    assert not any(t.is_alive() for t in threads), "deadlock: _settling and the write lock"
    assert errors == []
