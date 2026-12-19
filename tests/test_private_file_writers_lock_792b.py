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
