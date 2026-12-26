"""The offline lock (L-general-1892): one switch, enforced where every
connection passes, refuses anything past this computer and this network."""

from __future__ import annotations

import socket

import pytest

from tessellate.core import egress


@pytest.fixture(autouse=True)
def _unlock():
    egress.install()
    yield
    egress.set_offline_lock(False)


def test_lock_is_off_on_a_fresh_notebook(app_state, client):
    assert app_state.get_preference("offline_lock", None) in (None, False)
    prefs, receipt = client.get("/preferences").json(), client.get("/privacy/receipt").json()
    assert prefs["offline_lock"] is False and receipt["offline_lock"] is False


def test_locked_refuses_a_name_lookup_and_an_internet_address():
    egress.set_offline_lock(True)
    with pytest.raises(egress.OfflineLockError):
        socket.getaddrinfo("example.com", 443)
    with pytest.raises(egress.OfflineLockError):
        socket.create_connection(("93.184.216.34", 443), timeout=0.2)


def test_locked_still_lets_this_computer_and_its_network_through():
    egress.set_offline_lock(True)
    # Loopback names resolve without any exception from the lock.
    assert socket.getaddrinfo("localhost", 80)
    for host in ("127.0.0.1", "192.168.1.20", "10.0.0.5", "printer.local"):
        assert egress.scope_of(host) != "internet"


def test_unlocking_lets_the_lookup_reach_the_resolver_again(monkeypatch):
    egress.set_offline_lock(True)
    egress.set_offline_lock(False)
    try:
        socket.getaddrinfo("invalid.invalid", 80)
    except egress.OfflineLockError:  # pragma: no cover
        pytest.fail("the lock refused after it was turned off")
    except OSError as exc:  # no network in the sandbox: a resolver error, not the lock, is the pass
        assert not isinstance(exc, egress.OfflineLockError)


def test_the_preference_turns_the_lock_on_and_back_off(client):
    saved = client.put("/preferences", json={"offline_lock": True}).json()
    assert saved["offline_lock"] is True
    assert egress.offline_lock() is True
    client.put("/preferences", json={"offline_lock": False})
    assert egress.offline_lock() is False


def test_the_receipt_lists_what_runs_only_on_a_press(client):
    rows = client.get("/privacy/receipt").json()["on_request"]
    assert len(rows) >= 4 and all(r["label"] and r["reaches"] for r in rows)
    #: docs/PRIVACY.md names these two; the receipt left them out (2026-12-24).
    said = " ".join(r["label"] for r in rows)
    assert "Get preview" in said and "outside program" in said


def test_a_locked_web_search_says_so_instead_of_a_500(client):
    client.put("/preferences", json={"web_search_enabled": True, "offline_lock": True})
    res = client.get("/websearch", params={"q": "tessellate"})
    assert res.status_code == 403
    body = res.json()
    assert body["code"] == "offline_lock"
    assert "Offline lock" in body["detail"]
    assert "Settings, Privacy" in body["detail"]


def test_a_system_proxy_cannot_hide_an_internet_address_from_the_lock(monkeypatch):
    import requests

    monkeypatch.setenv("HTTPS_PROXY", "http://127.0.0.1:9")
    monkeypatch.setenv("https_proxy", "http://127.0.0.1:9")
    monkeypatch.delenv("NO_PROXY", raising=False)
    monkeypatch.delenv("no_proxy", raising=False)
    egress.set_offline_lock(True)
    with pytest.raises(requests.exceptions.ConnectionError) as caught:
        requests.get("https://example.com/", timeout=2)
    assert "Offline lock" in str(caught.value)
    egress.set_offline_lock(False)
    import os

    assert "NO_PROXY" not in os.environ
