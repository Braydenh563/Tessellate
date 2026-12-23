"""A lock locks, also when the disk has no room for what it writes (reported by the soak run, 2026-12-22).

"Lock everywhere" wrote the ended tool tokens first, so a full disk answered an
error with every session and the private notes still open. A plain lock whose
new reminder key could not be saved read the old one again, so a notification
left on screen worked on a locked notebook.
"""

from __future__ import annotations

import errno

import pytest

from tessellate.api import routes_auth
from tessellate.core import mcp_clients, reminder_token, sync_state


def _full(*_args, **_kwargs):
    raise OSError(errno.ENOSPC, "No space left on device")


@pytest.mark.parametrize("where", [(mcp_clients, "revoke_all"), (sync_state, "revoke_passes")])
def test_lock_everywhere_ends_every_session_on_a_full_disk(client, monkeypatch, where):
    closed = []
    monkeypatch.setattr(routes_auth.vault, "close", lambda: closed.append(True))
    monkeypatch.setitem(routes_auth._active_tokens, "another", [0.0, 0.0])  # noqa: SLF001
    monkeypatch.setattr(*where, _full)
    try:
        said = client.post("/auth/lock-all").status_code
    except OSError:
        said = 500  # the test client raises what a server would answer
    assert said >= 500, "a tool token that could not be ended is not called ended"
    assert closed and not routes_auth._active_tokens  # noqa: SLF001


def test_a_reminder_key_that_cannot_be_saved_is_forgotten_all_the_same(tmp_path, monkeypatch):
    held = reminder_token.mint(7, now=1_000_000, data_dir=tmp_path)
    monkeypatch.setattr(reminder_token, "_write", _full)
    reminder_token.rotate(tmp_path)
    assert reminder_token.verify(held["token"], 7, "done", now=1_000_001, data_dir=tmp_path) is False
    reminder_token.forget_process()  # a restart
    assert reminder_token.verify(held["token"], 7, "done", now=1_000_001, data_dir=tmp_path) is False
