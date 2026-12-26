"""Changing the password, and the state Settings, Account reports.

The risk this file guards is specific: the vault key is wrapped with a key
derived from the password, so a password change that doesn't re-wrap it leaves
a notebook whose password no longer opens its own private notes, silently,
and unrecoverably.
"""

from __future__ import annotations

import pytest

from tessellate.core import limits


def _setup(client, password="first-pass"):
    token = client.post("/auth/setup", json={"password": password}).json()["token"]
    return {"X-Auth-Token": token}


def test_account_reports_the_current_state(client):
    headers = _setup(client)
    body = client.get("/auth/account", headers=headers).json()
    assert body["configured"] is True
    assert body["username"] == "owner"
    assert body["active_sessions"] == 1
    # Nothing secret is exposed, no hash, no token.
    assert "password_hash" not in body
    assert "token" not in body


def test_account_needs_an_unlocked_session(client):
    _setup(client)
    assert client.get("/auth/account").status_code == 401


def test_password_change_swaps_the_password(client):
    headers = _setup(client)
    changed = client.post(
        "/auth/change-password",
        json={"current_password": "first-pass", "new_password": "second-pass"},
        headers=headers,
    )
    assert changed.status_code == 200

    client.post("/auth/lock", headers={"X-Auth-Token": changed.json()["token"]})
    response = client.post("/auth/unlock", json={"password": "first-pass"})
    assert response.status_code == 401
    response = client.post("/auth/unlock", json={"password": "second-pass"})
    assert response.status_code == 200


def test_password_change_keeps_private_notes_readable(client):
    """The reason the endpoint re-wraps the vault instead of just re-hashing.

    Without the re-wrap this note would still exist, still be flagged private,
    and never decrypt again.
    """
    headers = _setup(client)
    entry = client.post(
        "/entries", json={"content": "a private thought"}, headers=headers
    ).json()
    made = client.post(
        f"/entries/{entry['id']}/privacy", json={"private": True}, headers=headers
    )
    assert made.json()["is_private"] is True

    changed = client.post(
        "/auth/change-password",
        json={"current_password": "first-pass", "new_password": "second-pass"},
        headers=headers,
    )
    assert changed.status_code == 200

    client.post("/auth/lock", headers={"X-Auth-Token": changed.json()["token"]})
    reopened = client.post("/auth/unlock", json={"password": "second-pass"}).json()
    assert reopened["vault_open"] is True
    after = client.get(
        f"/entries/{entry['id']}", headers={"X-Auth-Token": reopened["token"]}
    ).json()
    assert after["content"] == "a private thought"
    assert after["is_private"] is True


def test_password_change_refuses_a_wrong_current_password(client):
    """Holding a valid token proves the session is unlocked. It does not prove
    the person at the keyboard knows the password, and this is the one action
    that can lock someone out of their own notes."""
    headers = _setup(client)
    response = client.post(
        "/auth/change-password",
        json={"current_password": "not-it", "new_password": "second-pass"},
        headers=headers,
    )
    assert response.status_code == 401
    # The old password still works, i.e. nothing was half-applied.
    response = client.post("/auth/unlock", json={"password": "first-pass"})
    assert response.status_code == 200


def test_password_change_refuses_reusing_the_same_password(client):
    headers = _setup(client)
    response = client.post(
        "/auth/change-password",
        json={"current_password": "first-pass", "new_password": "first-pass"},
        headers=headers,
    )
    assert response.status_code == 400


def test_password_change_ends_other_sessions(client):
    headers = _setup(client)
    other = client.post("/auth/unlock", json={"password": "first-pass"}).json()
    other_headers = {"X-Auth-Token": other["token"]}
    assert client.get("/auth/account", headers=other_headers).status_code == 200

    changed = client.post(
        "/auth/change-password",
        json={"current_password": "first-pass", "new_password": "second-pass"},
        headers=headers,
    )
    assert changed.status_code == 200
    # The session that made the change keeps working, via a fresh token.
    assert client.get(
        "/auth/account", headers={"X-Auth-Token": changed.json()["token"]}
    ).status_code == 200
    # Everything else is signed out.
    assert client.get("/auth/account", headers=other_headers).status_code == 401
    assert client.get("/auth/account", headers=headers).status_code == 401


def test_lock_all_ends_every_session(client):
    headers = _setup(client)
    ended = client.post("/auth/lock-all", headers=headers)
    assert ended.status_code == 200
    assert client.get("/auth/account", headers=headers).status_code == 401


def test_lock_all_also_kills_a_reminder_notification_token(client):
    """SEC-A5: a notification left on screen cannot act after the panic button."""
    from tessellate.core import deps, reminder_token

    headers = _setup(client)
    data_dir = deps.get_config().data_dir
    token = reminder_token.mint(7, now=1_000_000, data_dir=data_dir)["token"]
    assert reminder_token.verify(token, 7, "done", now=1_000_001, data_dir=data_dir)
    response = client.post("/auth/lock-all", headers=headers)
    assert response.status_code == 200
    assert not reminder_token.verify(token, 7, "done", now=1_000_001, data_dir=data_dir)


def test_an_open_jobs_stream_ends_when_its_session_is_locked(client, monkeypatch):
    """SEC-A6: the stream was gated only when it opened. Driven without the
    HTTP client, which serialises requests and cannot lock mid-stream."""
    import asyncio

    from starlette.requests import Request

    from tessellate.api import routes_auth, routes_tasks

    monkeypatch.setattr(routes_tasks, "_STREAM_POLL_SECONDS", 0.01)
    token = _setup(client)["X-Auth-Token"]
    scope = {"type": "http", "method": "GET", "path": "/jobs/stream", "headers": [], "query_string": b"",
             "app": client.app, "client": ("127.0.0.1", 1), "server": ("testserver", 80)}

    async def never() -> dict:
        await asyncio.sleep(3600)
        return {}

    async def run() -> int:
        response = await routes_tasks.jobs_stream(Request(scope, never), seconds=30, limit=5, x_auth_token=token)
        chunks = 0
        async for _chunk in response.body_iterator:
            chunks += 1
            if chunks == 1:
                routes_auth._active_tokens.clear()
        return chunks

    assert asyncio.run(asyncio.wait_for(run(), 10)) >= 1


def test_rotate_vault_key_invalidates_old_tokens_and_unlock_still_works(client):
    headers = _setup(client)
    other = client.post("/auth/unlock", json={"password": "first-pass"}).json()
    other_headers = {"X-Auth-Token": other["token"]}
    assert client.get("/auth/account", headers=other_headers).status_code == 200

    rotated = client.post(
        "/auth/rotate-vault-key",
        json={"current_password": "first-pass"},
        headers=headers,
    )
    assert rotated.status_code == 200
    assert rotated.json()["rotated"] is True

    # Every session live before the rotation is gone, including the caller's
    # old token: a fresh one came back in the response instead.
    assert client.get("/auth/account", headers=other_headers).status_code == 401
    assert client.get("/auth/account", headers=headers).status_code == 401
    fresh_headers = {"X-Auth-Token": rotated.json()["token"]}
    assert client.get("/auth/account", headers=fresh_headers).status_code == 200

    # The password didn't change, so unlocking with it still works.
    client.post("/auth/lock", headers=fresh_headers)
    reopened = client.post("/auth/unlock", json={"password": "first-pass"})
    assert reopened.status_code == 200


def test_rotate_vault_key_keeps_private_notes_readable(client):
    """The point of the whole endpoint: notes survive under the new key."""
    headers = _setup(client)
    entry = client.post(
        "/entries", json={"content": "a private thought"}, headers=headers
    ).json()
    client.post(
        f"/entries/{entry['id']}/privacy", json={"private": True}, headers=headers
    )

    rotated = client.post(
        "/auth/rotate-vault-key",
        json={"current_password": "first-pass"},
        headers=headers,
    )
    assert rotated.status_code == 200
    assert rotated.json()["notes_reencrypted"] == 1

    fresh_headers = {"X-Auth-Token": rotated.json()["token"]}
    after = client.get(f"/entries/{entry['id']}", headers=fresh_headers).json()
    assert after["content"] == "a private thought"
    assert after["is_private"] is True

    # And after a lock/unlock cycle, i.e. from the wrapped key stored on disk.
    client.post("/auth/lock", headers=fresh_headers)
    reopened = client.post("/auth/unlock", json={"password": "first-pass"}).json()
    assert reopened["vault_open"] is True
    again = client.get(
        f"/entries/{entry['id']}", headers={"X-Auth-Token": reopened["token"]}
    ).json()
    assert again["content"] == "a private thought"


def test_rotate_vault_key_refuses_a_wrong_current_password(client):
    headers = _setup(client)
    entry = client.post(
        "/entries", json={"content": "a private thought"}, headers=headers
    ).json()
    client.post(
        f"/entries/{entry['id']}/privacy", json={"private": True}, headers=headers
    )

    response = client.post(
        "/auth/rotate-vault-key",
        json={"current_password": "not-it"},
        headers=headers,
    )
    assert response.status_code == 401
    # The session survives a refused rotation, nothing was touched.
    assert client.get("/auth/account", headers=headers).status_code == 200
    still_there = client.get(f"/entries/{entry['id']}", headers=headers).json()
    assert still_there["content"] == "a private thought"


def test_rotate_vault_key_refuses_an_unauthenticated_caller(client):
    _setup(client)
    response = client.post(
        "/auth/rotate-vault-key", json={"current_password": "first-pass"}
    )
    assert response.status_code == 401


def test_rotate_vault_key_interrupted_leaves_notes_readable_with_the_old_key(
    client, monkeypatch
):
    """Simulates a failure partway through re-encryption (a corrupt row, a
    crash mid-loop) and proves nothing was committed: the vault row and every
    note's ciphertext are untouched, and the OLD password still opens them."""
    from tessellate.core import crypto

    headers = _setup(client)
    entry = client.post(
        "/entries", json={"content": "a private thought"}, headers=headers
    ).json()
    client.post(
        f"/entries/{entry['id']}/privacy", json={"private": True}, headers=headers
    )

    real_encrypt = crypto.encrypt
    calls = {"n": 0}

    def _boom(dek, plaintext):
        calls["n"] += 1
        raise RuntimeError("simulated crash mid-rotation")

    monkeypatch.setattr(crypto, "encrypt", _boom)
    with pytest.raises(RuntimeError):
        client.post(
            "/auth/rotate-vault-key",
            json={"current_password": "first-pass"},
            headers=headers,
        )
    assert calls["n"] >= 1
    monkeypatch.setattr(crypto, "encrypt", real_encrypt)

    # The session token from before the crash is still valid, commit never
    # ran: and the note is still readable under the untouched, old key.
    still_there = client.get(f"/entries/{entry['id']}", headers=headers).json()
    assert still_there["content"] == "a private thought"

    client.post("/auth/lock", headers=headers)
    response = client.post("/auth/unlock", json={"password": "first-pass"})
    assert response.status_code == 200


def test_unlock_throttles_a_run_of_wrong_passwords(client, monkeypatch):
    """bcrypt makes each guess slow; this makes *many* guesses slow. The app
    binds localhost, but people put it behind tunnels to reach it from a
    phone, a server log showed a public address arriving through a proxy , 
    and a four-character floor is PIN territory without a throttle."""
    import time as real_time
    import types

    from tessellate.api import routes_auth

    monkeypatch.setattr(routes_auth, "_failed_unlocks", [])
    _setup(client)
    # A fixed clock (CI 0f37f1b69: five bcrypt checks on a loaded runner outlasted the wait they earned, so the right
    # password got in): the throttle's own reads stand still, nothing else in the module's `time` changes.
    clock = types.SimpleNamespace(**{k: getattr(real_time, k) for k in dir(real_time) if not k.startswith("__")})
    clock.time = lambda: 1_900_000_000.0
    monkeypatch.setattr(routes_auth, "time", clock)
    for _ in range(routes_auth._FAILURE_ALLOWANCE):
        response = client.post("/auth/unlock", json={"password": "nope"})
        assert response.status_code == 401

    # Inside the earned wait even the right password is refused, the 429
    # names the wait so the owner knows it is a throttle, not a lockout.
    refused = client.post("/auth/unlock", json={"password": "first-pass"})
    assert refused.status_code == 429
    assert "try again" in refused.json()["detail"].lower()


def test_unlock_forgives_once_the_wait_has_passed(client, monkeypatch):
    from tessellate.api import routes_auth

    monkeypatch.setattr(routes_auth, "_failed_unlocks", [])
    _setup(client)
    for _ in range(routes_auth._FAILURE_ALLOWANCE):
        client.post("/auth/unlock", json={"password": "nope"})

    # Age the failures past the wait they earned; the right password gets in
    # and wipes the slate, so the next wrong guess starts from zero. Both
    # layers since §12 S2: this client's own list and the global backstop.
    routes_auth._failed_unlocks[:] = [t - 5 for t in routes_auth._failed_unlocks]
    for failures in routes_auth._failed_by_client.values():
        failures[:] = [t - 5 for t in failures]
    response = client.post("/auth/unlock", json={"password": "first-pass"})
    assert response.status_code == 200
    assert routes_auth._failed_unlocks == []
    assert routes_auth._failed_by_client == {}


def test_full_auth_flow(client):
    # Fresh app: setup required, API open (nothing to protect yet).
    # `auto_session` is False: sign-in is on by default (INBOX 426 aa).
    # `reset_here` is False: the test client is not a loopback address (INBOX 663).
    # `marked` is empty: nothing marked this page as another device (L-general-8503).
    assert client.get("/auth/status").json() == {"setup_required": True, "auto_session": False, "reset_here": False, "pin_here": False, "hello_here": False, "marked": "", "restore_offer": None, "limits": limits.values()}
    response = client.post("/entries", json={"content": "pre-password note"})
    assert response.status_code == 201

    token = client.post("/auth/setup", json={"password": "hunter22"}).json()["token"]
    assert client.get("/auth/status").json() == {"setup_required": False, "auto_session": False, "reset_here": False, "pin_here": False, "hello_here": False, "marked": "", "restore_offer": None, "limits": limits.values()}

    # Once a password exists the data routes lock without a token…
    assert client.get("/entries").status_code == 401
    response = client.post("/auth/setup", json={"password": "again"})
    assert response.status_code == 400

    # …and open with one.
    ok = client.get("/entries", headers={"X-Auth-Token": token})
    assert ok.status_code == 200 and len(ok.json()) == 1

    # Wrong password rejected; right password issues a fresh token.
    response = client.post("/auth/unlock", json={"password": "wrong"})
    assert response.status_code == 401
    token2 = client.post("/auth/unlock", json={"password": "hunter22"}).json()["token"]

    # Locking kills that token.
    client.post("/auth/lock", headers={"X-Auth-Token": token2})
    assert client.get("/entries", headers={"X-Auth-Token": token2}).status_code == 401


def test_the_jobs_stream_route_ends_when_its_header_session_is_signed_out(client, monkeypatch):
    """SEC-A6, through the real route. The panel opens the stream with `fetch`
    and the `X-Auth-Token` header (EventSource cannot send one, so none is
    used), the same source `require_unlock` reads; the per-tick check reads it
    too. The session is signed out once the stream has passed its opening check."""
    from tessellate.api import routes_auth, routes_tasks

    monkeypatch.setattr(routes_tasks, "_STREAM_POLL_SECONDS", 0.02)
    headers = _setup(client)
    real = routes_tasks.list_tasks
    ticks: list[int] = []
    still_open = routes_auth.session_still_open

    def checked(*args, **kwargs):  # noqa: ANN002, ANN003, ANN202
        ticks.append(1)
        return still_open(*args, **kwargs)

    monkeypatch.setattr(routes_auth, "session_still_open", checked)

    listed: list[int] = []

    def list_then_sign_out() -> dict:
        body = real()
        listed.append(1)
        routes_auth._active_tokens.clear()
        return body

    monkeypatch.setattr(routes_tasks, "list_tasks", list_then_sign_out)
    with client.stream("GET", "/jobs/stream?seconds=30", headers=headers) as reply:
        assert reply.status_code == 200
        body = "".join(reply.iter_text())
    assert "event: jobs" in body
    #: Event, not a clock: a stream that kept running would list the tasks again
    #: on its second look, so one listing means it ended at the first check.
    assert len(listed) == 1


@pytest.mark.parametrize("act", ["lock-all", "change-password"])
def test_lock_all_and_a_password_change_end_every_tool_token(client, act):
    """L-general-450: an MCP token kept reading and writing after the panic
    button and after a password change."""
    from tessellate.core import mcp_clients

    headers = _setup(client)
    made = client.post("/mcp-clients", json={"name": "Claude", "writes": True, "current_password": "first-pass"}, headers=headers).json()
    assert mcp_clients.match(made["token"]) is not None
    body = {"current_password": "first-pass", "new_password": "second-pass"} if act == "change-password" else None
    reply = client.post(f"/auth/{act}", json=body, headers=headers)
    assert reply.status_code == 200
    assert mcp_clients.match(made["token"]) is None
