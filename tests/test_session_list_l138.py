"""Source text: the session rows are driven through the client; the source half checks the Settings list names each session and offers sign-out, which needs a browser to render.

L-general-138: "Open sessions 47" said a number and nothing else.

Reloads do not mint sessions (measured); each fresh browser profile or
password unlock does, and an abandoned one lives until the idle limit. So the
list names each session's device and last use, ends one, and states the expiry.
"""

from __future__ import annotations

from fastapi.testclient import TestClient

from tessellate.api import routes_auth
from tessellate.core import deps, lantrust, vault
from tests._app_js import app_js_text

PASSWORD = "the owner's password"
CHROME = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/120.0 Safari/537.36"
PHONE = "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) Safari/604.1"


def _h(token):
    return {"X-Auth-Token": token}


def _two_sessions(client):
    lantrust.set_flag(deps.get_config().data_dir, "ask_new_devices", False)
    first = client.post("/auth/setup", json={"password": PASSWORD}, headers={"user-agent": CHROME}).json()["token"]
    second = client.post("/auth/unlock", json={"password": PASSWORD}, headers={"user-agent": PHONE}).json()["token"]
    return first, second


def test_the_list_names_devices_and_never_a_token(client):
    first, second = _two_sessions(client)
    body = client.get("/auth/sessions", headers=_h(first)).json()
    assert len(body["sessions"]) == 2
    assert {row["device"] for row in body["sessions"]} == {"Chrome on Windows", "Safari on iPhone"}
    assert [row["current"] for row in body["sessions"]].count(True) == 1
    assert body["idle_minutes"] == 720 and body["max_days"] == 7
    assert first not in str(body) and second not in str(body)


def test_ending_another_session_kills_its_token_but_not_your_own(client):
    first, second = _two_sessions(client)
    rows = client.get("/auth/sessions", headers=_h(first)).json()["sessions"]
    mine = next(row for row in rows if row["current"])
    other = next(row for row in rows if not row["current"])
    response = client.post("/auth/sessions/end", json={"id": mine["id"]}, headers=_h(first))
    assert response.status_code == 400
    response = client.post("/auth/sessions/end", json={"id": other["id"]}, headers=_h(first))
    assert response.status_code == 200
    assert second not in routes_auth._active_tokens and first in routes_auth._active_tokens
    response = client.post("/auth/sessions/end", json={"id": other["id"]}, headers=_h(first))
    assert response.status_code == 404
    assert len(client.get("/auth/sessions", headers=_h(first)).json()["sessions"]) == 1


def test_the_list_needs_a_session(client):
    _two_sessions(client)
    response = client.get("/auth/sessions")
    assert response.status_code in (401, 403)


def test_settings_lists_sessions_with_an_end_button_and_the_expiry():
    js = app_js_text()
    assert "/auth/sessions" in js and "/auth/sessions/end" in js
    assert "account-sessions" in js and "idle_minutes" in js
    from pathlib import Path

    html = Path("frontend/surfaces/settings.html").read_text()
    assert 'id="account-sessions"' in html
