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


def test_locked_refuses_a_connect_to_the_proxy_the_environment_names(monkeypatch):
    """A loopback proxy is this computer, yet the request goes on through it (audit 2026-12-21, H1)."""
    server = socket.socket()
    server.bind(("127.0.0.1", 0))
    server.listen(1)
    port = server.getsockname()[1]
    try:
        monkeypatch.setenv("HTTPS_PROXY", f"http://127.0.0.1:{port}")
        egress.set_offline_lock(True)
        with pytest.raises(egress.OfflineLockError):
            socket.create_connection(("127.0.0.1", port), timeout=0.5)
        monkeypatch.delenv("HTTPS_PROXY")
        monkeypatch.delenv("https_proxy", raising=False)
        monkeypatch.delenv("HTTP_PROXY", raising=False)
        monkeypatch.delenv("http_proxy", raising=False)
        monkeypatch.delenv("ALL_PROXY", raising=False)
        monkeypatch.delenv("all_proxy", raising=False)
        socket.create_connection(("127.0.0.1", port), timeout=0.5).close()
    finally:
        server.close()
