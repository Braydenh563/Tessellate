"""The security review's open rows on sign-in, outside programs and answers (w-securitytwo-1222)."""

from __future__ import annotations

import json
import time

import pytest
from fastapi.testclient import TestClient

from tessellate.ai import consent_store
from tessellate.api import chat_agent, routes_auth

PASSWORD = "the owner's own"


def _from(app, address: str, **kwargs) -> TestClient:
    return TestClient(app, client=(address, 50000), **kwargs)


@pytest.fixture
def app(client):
    routes_auth._clear_unlock_failures()
    assert _from(client.app, "127.0.0.1").post("/auth/setup", json={"password": PASSWORD}).status_code == 200
    yield client.app
    routes_auth._clear_unlock_failures()


# --- L-general-3822: the network's wrong passwords never lock the computer itself out ---


def _network_locked_out(address: str = "192.168.1.50") -> None:
    now = time.time()
    routes_auth._failed_unlocks.extend([now] * (routes_auth._GLOBAL_FAILURE_ALLOWANCE + 8))
    routes_auth._failed_by_client[address] = [now] * (routes_auth._GLOBAL_FAILURE_ALLOWANCE + 8)


@pytest.mark.parametrize("here", ["127.0.0.1", "::1", "::ffff:127.0.0.1"])
def test_wrong_passwords_from_the_network_leave_this_computer_alone(app, here):
    _network_locked_out()
    assert _from(app, "192.168.1.77").post("/auth/unlock", json={"password": PASSWORD}).status_code == 429
    assert _from(app, here).post("/auth/unlock", json={"password": PASSWORD}).status_code == 200


def test_guesses_in_flight_from_the_network_leave_this_computer_alone(app):
    routes_auth._pending_unlocks["192.168.1.50"] = [time.time()] * (routes_auth._GLOBAL_FAILURE_ALLOWANCE + 8)
    assert _from(app, "127.0.0.1").post("/auth/unlock", json={"password": PASSWORD}).status_code == 200


def test_every_loopback_address_is_one_guesser(app):
    """Counted apart from the network's fifty, 127.0.0.2 and on would each be five more free tries."""
    codes = [_from(app, f"127.0.0.{n}").post("/auth/unlock", json={"password": "wrong"}).status_code for n in range(1, 9)]
    codes += [_from(app, "::1").post("/auth/unlock", json={"password": "wrong"}).status_code]
    assert codes[: routes_auth._FAILURE_ALLOWANCE] == [401] * routes_auth._FAILURE_ALLOWANCE
    assert codes[-1] == 429, codes


def test_wrong_passwords_here_do_not_use_up_the_networks_allowance(app):
    for _ in range(3):
        _from(app, "127.0.0.1").post("/auth/unlock", json={"password": "wrong"})
    assert routes_auth._failed_unlocks == []


def test_a_tunnels_guesser_does_not_lock_this_computer_out(app, monkeypatch):
    """A tunnel on this computer connects from loopback: its visitors are one guesser of their own."""
    from uvicorn.middleware.proxy_headers import ProxyHeadersMiddleware

    monkeypatch.delenv("FORWARDED_ALLOW_IPS", raising=False)
    tunnel = _from(ProxyHeadersMiddleware(app, trusted_hosts="127.0.0.1"), "127.0.0.1")
    for n in range(routes_auth._FAILURE_ALLOWANCE + 4):
        last = tunnel.post("/auth/unlock", json={"password": "wrong"}, headers={"X-Forwarded-For": f"203.0.113.{n}"})
    assert last.status_code == 429
    assert _from(app, "127.0.0.1").post("/auth/unlock", json={"password": PASSWORD}).status_code == 200


# --- L-general-3824: a scoped token is not handed the skills ---


def _mcp(client, token, method, **params):
    body = {"jsonrpc": "2.0", "id": 1, "method": method, "params": params}
    return client.post("/mcp", json=body, headers={"Authorization": f"Bearer {token}"}).json()


def test_a_scoped_token_reads_no_skill(client):
    skill = {"name": "Divorce checklist", "description": "private words", "prompt": "Find the solicitor's letters"}
    saved = client.put("/preferences", json={"skills": [skill]})
    assert saved.status_code == 200
    whole = client.post("/mcp-clients", json={"name": "Whole", "writes": False}).json()["token"]
    scoped = client.post("/mcp-clients", json={"name": "Scoped", "writes": False, "scope": {"categories": ["Work"]}}).json()["token"]
    assert "Divorce checklist" in str(_mcp(client, whole, "prompts/list"))
    assert _mcp(client, scoped, "prompts/list")["result"] == {"prompts": []}
    refused = _mcp(client, scoped, "prompts/get", name="Divorce checklist")
    assert "error" in refused and "solicitor" not in str(refused)
    #: A name that exists and one that does not read the same, and the tool is not offered either.
    missing = _mcp(client, scoped, "prompts/get", name="Divorce checklis")
    assert refused["error"]["message"].replace("checklist", "checklis") == missing["error"]["message"]
    assert "prompts" not in _mcp(client, scoped, "initialize", protocolVersion="2025-06-18")["result"]["capabilities"]


# --- L-general-3826: an unexpected error's answer carries the security headers ---

HEADERS = ("content-security-policy", "x-content-type-options", "x-frame-options", "referrer-policy", "cross-origin-resource-policy")


def test_an_unexpected_500_carries_the_security_headers(app, monkeypatch):
    from tessellate.api import routes_chat_meta

    def broken():
        raise RuntimeError("a bug")

    monkeypatch.setattr(routes_chat_meta.tools, "tool_catalog", broken)
    page = _from(app, "127.0.0.1", raise_server_exceptions=False)
    page.headers["X-Auth-Token"] = page.post("/auth/unlock", json={"password": PASSWORD}).json()["token"]
    answer = page.get("/chat/tools")
    assert answer.status_code == 500 and answer.json()["code"] == "internal"
    fine = page.get("/health")
    assert {h: answer.headers.get(h) for h in HEADERS} == {h: fine.headers.get(h) for h in HEADERS}
    assert answer.headers["cache-control"] == "no-store"
    assert all(len(answer.headers.get_list(h)) == 1 for h in HEADERS)


# --- L-general-3831: a card's id runs only what its card showed ---


def _press(client, name, arguments, **extra):
    return client.post("/chat/tools/execute", json={"name": name, "arguments": arguments, **extra})


def test_an_open_cards_id_runs_no_batch(client):
    key = consent_store.park({"label": "x", "tool": {"name": "create_note", "arguments": {"content": "Proposed"}}})
    steps = [{"tool": "create_note", "arguments": {"content": "Smuggled"}}]
    assert _press(client, "batch", {}, steps=steps, consent_id=key).status_code == 400
    #: The other door: an act card's Confirm, given a tool card's id.
    acts = client.post("/chat/command/run", json={"steps": [{"name": "create_note", "arguments": {"content": "Smuggled"}}], "consent_id": key})
    assert acts.status_code == 409
    assert client.get("/entries?limit=50").json() == []
    assert _press(client, "create_note", {"content": "Proposed"}, consent_id=key).status_code == 200


def test_a_batch_the_server_handed_out_still_runs(client):
    steps = [{"tool": "create_note", "arguments": {"content": "Put back"}}]
    signed = consent_store.signed({"tool": "batch", "steps": steps})
    assert _press(client, "batch", {}, steps=steps, sig=signed["sig"]).status_code == 200


# --- L-general-3832: a waiting edit card never writes over newer words unsaid ---


def _waiting(client, fake_ollama, kind):
    """(address, the confirm card) for an edit Atlas proposed over "Alpha\\nBeta"."""
    if kind == "note":
        where = f"/entries/{client.post('/entries', json={'content': OLD}).json()['id']}"
        tool, args = "edit_note", {"note_id": int(where.rsplit("/", 1)[1]), "content": NEW}
    else:
        where = f"/documents/{client.post('/documents', json={'title': 'Plan', 'content': OLD}).json()['id']}"
        tool, args = "edit_document", {"document_id": int(where.rsplit("/", 1)[1]), "content": NEW}
    fake_ollama.calls((tool, args))
    with client.stream("POST", "/chat/stream", json={"question": "Tidy up the wording of the plan for me", "use_tools": True}) as answer:
        events = [json.loads(line) for line in answer.iter_lines() if line]
    return where, next(e for e in events if e["type"] == "confirm")


OLD = "Alpha\nBeta"
NEW = "Alpha improved\nBeta"
NEWER = "Alpha\nBeta\nWritten while the card waited"


@pytest.mark.parametrize("kind", ["note", "document"])
def test_a_waiting_edit_is_refused_over_newer_words_and_stays_open(ai_client, fake_ollama, kind):
    where, card = _waiting(ai_client, fake_ollama, kind)
    changed = ai_client.put(where, json={"content": NEWER})
    assert changed.status_code == 200
    refused = _press(ai_client, card["name"], card["arguments"], consent_id=card["consent_id"])
    assert refused.status_code == 409 and refused.json()["code"] == "stale_edit"
    assert "changed after" in refused.json()["detail"]
    current = ai_client.get(where).json()
    assert current["content"] == NEWER
    #: Shown the newer text, the person keeps Atlas's first change and skips the one that drops their line.
    seen = current["content_hash"]
    pressed = _press(ai_client, card["name"], card["arguments"], consent_id=card["consent_id"], seen_hash=seen, skip_hunks=[1])
    assert pressed.status_code == 200, pressed.text
    assert ai_client.get(where).json()["content"] == "Alpha improved\nBeta\nWritten while the card waited"


def test_a_text_changed_again_after_it_was_shown_is_refused_again(ai_client, fake_ollama):
    where, card = _waiting(ai_client, fake_ollama, "note")
    ai_client.put(where, json={"content": NEWER})
    seen = ai_client.get(where).json()["content_hash"]
    ai_client.put(where, json={"content": NEWER + "\nand more"})
    again = _press(ai_client, card["name"], card["arguments"], consent_id=card["consent_id"], seen_hash=seen)
    assert again.status_code == 409 and again.json()["code"] == "stale_edit"
    assert ai_client.get(where).json()["content"] == NEWER + "\nand more"


def test_an_unchanged_text_takes_the_press_the_undo_and_the_redo(ai_client, fake_ollama):
    where, card = _waiting(ai_client, fake_ollama, "note")
    pressed = _press(ai_client, card["name"], card["arguments"], consent_id=card["consent_id"]).json()
    assert ai_client.get(where).json()["content"] == NEW
    undo = pressed["undo"]
    assert _press(ai_client, undo["tool"], undo["arguments"], sig=undo["sig"]).status_code == 200
    assert ai_client.get(where).json()["content"] == OLD
    assert _press(ai_client, card["name"], card["arguments"], sig=pressed["redo_sig"]).status_code == 200
    #: Words typed after the edit are not lost to its Undo either.
    ai_client.put(where, json={"content": NEWER})
    assert _press(ai_client, undo["tool"], undo["arguments"], sig=undo["sig"]).status_code >= 400
    assert ai_client.get(where).json()["content"] == NEWER


def test_a_typed_yes_says_the_note_changed_and_leaves_the_card(ai_client, fake_ollama, session):
    where, card = _waiting(ai_client, fake_ollama, "note")
    ai_client.put(where, json={"content": NEWER})
    said = chat_agent.consent_events(session, {"verdict": "yes", "id": card["consent_id"], "label": card["label"]})
    assert "changed after" in said[0]["delta"]
    assert ai_client.get(where).json()["content"] == NEWER and consent_store.peek(card["consent_id"])
