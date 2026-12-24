"""L-general-792: the sweep cannot unseal a picture a request made private meanwhile.

`private_files._settle` reads a row's privacy and then writes the file. The
unlock sweep and a request both call it; one reading "ordinary" and writing
after the other's seal left the picture plain until the next unlock. The two
now take one lock, so a seal that lands between the sweep's read and its write
is applied after it, never before.
"""

from __future__ import annotations

import sqlite3
import threading

from tessellate.core import deps, sealed_files, vault
from tessellate.entry import private_files
from tests.test_private_note_media_784 import _note, _sealed, _upload, signed_in  # noqa: F401


def _flag(upload_id: int, value: int) -> None:
    conn = sqlite3.connect(deps.get_config().db_path)
    conn.execute("UPDATE media_uploads SET in_private_note = ? WHERE id = ?", (value, upload_id))
    conn.commit()
    conn.close()


def test_a_seal_landing_between_the_sweeps_read_and_write_is_not_undone(signed_in):  # noqa: F811
    client = signed_in
    upload_id, name = _upload(client)
    _note(client, name, private=True)
    assert _sealed(name)
    conn = sqlite3.connect(deps.get_config().db_path)
    conn.execute("DELETE FROM entries")  # no private note shows it, or the sweep would only put the flag back
    conn.commit()
    conn.close()
    _flag(upload_id, 0)  # the crash the sweep repairs: a sealed file under an ordinary row

    real_unseal = sealed_files.unseal
    request_done = threading.Event()
    seen: list[bool] = []

    def request_side() -> None:
        with vault.acting_for(client.token):
            with deps.get_db().session() as session:
                private_files._settle(session.get_bind(), {("media", upload_id)})
        request_done.set()

    def unseal_with_a_request_landing(path):  # noqa: ANN001, ANN202
        _flag(upload_id, 1)  # the request's commit, after the sweep read "ordinary"
        threading.Thread(target=request_side, daemon=True).start()
        seen.append(request_done.wait(0.5))  # unserialized, it seals (a no-op) before the write below
        return real_unseal(path)

    sealed_files.unseal = unseal_with_a_request_landing
    try:
        with vault.request_scope(client.token):
            private_files.seal_legacy()
    finally:
        sealed_files.unseal = real_unseal
    assert request_done.wait(5), "the request's settle never ran"
    assert seen == [False], "the request's settle ran inside the sweep's read-write step"
    assert _sealed(name), "the sweep's write undid the seal that landed after its read"
