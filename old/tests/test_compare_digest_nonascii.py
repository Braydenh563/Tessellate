"""A wrong secret made of non-ASCII text is refused like a wrong ASCII one.

`hmac.compare_digest` raises TypeError for a `str` holding non-ASCII
characters, which was an HTTP 500 on /origin-handoff/take, on
/chat/tools/execute and in the OAuth sign-in; every site compares bytes now.
"""

from __future__ import annotations

import base64
import hashlib

import pytest
from fastapi.testclient import TestClient

from tessellate.ai import consent_store
from tessellate.api import routes_origin_handoff as handoff
from tessellate.core import mcp_oauth

ODD = "é😀"


@pytest.fixture(autouse=True)
def _fresh():
    handoff._held.clear()
    mcp_oauth.reset()
    yield
    handoff._held.clear()
    mcp_oauth.reset()


def test_handoff_take_with_a_non_ascii_secret_gets_an_empty_set(client):
    local = TestClient(client.app, base_url="http://127.0.0.1:8795", client=("127.0.0.1", 50000))
    put = local.post("/origin-handoff/put", json={"items": {"theme": "dark"}}).json()
    reply = local.post("/origin-handoff/take", json={"secret": ODD})
    assert reply.status_code == 200 and reply.json() == {"items": {}}
    # The wrong try left the held keys for the right secret.
    assert local.post("/origin-handoff/take", json={"secret": put["secret"]}).json() == {"items": {"theme": "dark"}}


def test_tag_matches_refuses_a_non_ascii_tag():
    assert consent_store.tag_matches("delete_note", {"note_id": 1}, None, ODD) is False
    good = consent_store.sign_call("delete_note", {"note_id": 1})
    assert consent_store.tag_matches("delete_note", {"note_id": 1}, None, good) is True


def test_execute_with_a_non_ascii_signature_is_a_400(client):
    reply = client.post("/chat/tools/execute", json={"name": "delete_note", "arguments": {"note_id": 1}, "sig": ODD})
    assert reply.status_code == 400


def test_oauth_client_lookup_and_pkce_refuse_non_ascii(client):
    assert mcp_oauth.client(ODD) is None
    assert mcp_oauth._verifier_matches("v" * 50, ODD * 20) is False
    digest = base64.urlsafe_b64encode(hashlib.sha256(b"v" * 50).digest()).rstrip(b"=").decode()
    assert mcp_oauth._verifier_matches("v" * 50, digest) is True


def test_oauth_token_with_a_non_ascii_client_id_is_refused_not_a_500(client):
    for form in (
        {"grant_type": "authorization_code", "code": "nope", "client_id": ODD, "code_verifier": "x" * 50},
        {"grant_type": "refresh_token", "refresh_token": "nope", "client_id": ODD},
    ):
        reply = client.post("/oauth/token", data=form)
        assert reply.status_code == 400


def test_oauth_code_exchange_with_a_non_ascii_client_id_is_invalid_grant(client, monkeypatch):
    code = "c" * 20
    entry = {"client_id": "abc", "redirect_uri": "https://x/cb", "challenge": "z" * 43, "token": "t", "refresh": "r", "writes": False}
    monkeypatch.setattr(mcp_oauth, "_sweep", lambda: None)
    mcp_oauth._codes[mcp_oauth._hash(code)] = entry
    with pytest.raises(mcp_oauth.OAuthError) as caught:
        mcp_oauth._by_code({"code": code, "client_id": ODD, "redirect_uri": "https://x/cb", "code_verifier": "v" * 50})
    assert caught.value.code == "invalid_grant"
