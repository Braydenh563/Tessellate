"""The desktop window opens localhost, and the old 127.0.0.1 origin's saved
settings cross once (owner, HANDOVER "Hello origin", 2026-11-10).

Real WebView2 / Windows is unverified here; the bridge page's logic is read
from its source and the server side is exercised for real.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from tessellate import __main__ as launcher
from tessellate.api import routes_origin_handoff as handoff

ROOT = Path(__file__).resolve().parents[1]
LOCAL = "http://127.0.0.1:8795"


@pytest.fixture(autouse=True)
def _clock(monkeypatch):
    now = {"t": 1000.0}
    monkeypatch.setattr(handoff, "_now", lambda: now["t"])
    handoff._held.clear()
    yield now
    handoff._held.clear()


def _local(client):
    return TestClient(client.app, base_url=LOCAL, client=("127.0.0.1", 50000))


# --- the window ---------------------------------------------------------------


def test_window_host_is_localhost_and_bind_stays_loopback(monkeypatch):
    monkeypatch.delenv("TESSELLATE_LOCAL_NAME", raising=False)
    assert launcher.window_host() == "tessellate.localhost"  # the default name (L-general-996)
    assert launcher.HOST == "127.0.0.1"
    src = (ROOT / "src" / "tessellate" / "__main__.py").read_text(encoding="utf-8")
    assert not re.search(r'host\s*=\s*["\']0\.0\.0\.0', src)


def test_first_open_goes_through_the_bridge_then_straight_to_localhost(monkeypatch, tmp_path):
    monkeypatch.setenv("TESSELLATE_DATA_DIR", str(tmp_path))
    monkeypatch.delenv("TESSELLATE_LOCAL_NAME", raising=False)
    monkeypatch.setitem(launcher._LOCALHOST_VERDICT, 8795, True)  # no real server to probe
    assert launcher._window_url(8795) == "http://127.0.0.1:8795/origin-bridge.html?to=localhost"
    assert launcher._window_url(8795) == "http://localhost:8795"
    assert launcher._window_url(8795) == "http://localhost:8795"


# --- the server side ----------------------------------------------------------


def test_put_then_take_once(client):
    local = _local(client)
    put = local.post("/origin-handoff/put", json={"items": {"theme": "dark", "zoom": "110"}}).json()
    assert put["count"] == 2
    took = local.post("/origin-handoff/take", json={"secret": put["secret"]}, headers={"Host": "localhost:8795"})
    assert took.json() == {"items": {"theme": "dark", "zoom": "110"}}
    assert local.post("/origin-handoff/take", json={"secret": put["secret"]}).json() == {"items": {}}


def test_the_token_is_never_carried(client):
    local = _local(client)
    secret = local.post("/origin-handoff/put", json={"items": {"token": "secret", "theme": "dark"}}).json()["secret"]
    assert local.post("/origin-handoff/take", json={"secret": secret}).json() == {"items": {"theme": "dark"}}


def test_it_expires(client, _clock):
    local = _local(client)
    secret = local.post("/origin-handoff/put", json={"items": {"a": "b"}}).json()["secret"]
    _clock["t"] += handoff.TTL_SECONDS + 1
    assert local.post("/origin-handoff/take", json={"secret": secret}).json() == {"items": {}}


def test_it_is_bounded(client):
    local = _local(client)
    assert local.post("/origin-handoff/put", json={"items": {"k": "x" * (handoff.MAX_VALUE_CHARS + 1)}}).status_code == 413
    assert local.post("/origin-handoff/put", json={"items": {"k" * 200: "v"}}).status_code == 413
    many = {f"k{i}": "v" for i in range(handoff.MAX_KEYS + 1)}
    assert local.post("/origin-handoff/put", json={"items": many}).status_code == 413
    big = {f"k{i}": "x" * 200_000 for i in range(6)}
    assert local.post("/origin-handoff/put", json={"items": big}).status_code == 413


def test_other_devices_and_tunnels_are_refused(client):
    lan = TestClient(client.app, base_url="http://192.168.1.10:8795", client=("192.168.1.20", 50000))
    tunnel = TestClient(client.app, base_url=LOCAL, client=("127.0.0.1", 50000), headers={"X-Forwarded-For": "8.8.8.8"})
    for other in (lan, tunnel):
        assert other.post("/origin-handoff/put", json={"items": {"a": "b"}}).status_code == 403
        assert other.post("/origin-handoff/take").status_code == 403
    assert handoff._held == {}


def test_a_stranger_cannot_take_what_this_computer_put(client):
    secret = _local(client).post("/origin-handoff/put", json={"items": {"a": "b"}}).json()["secret"]
    lan = TestClient(client.app, base_url="http://192.168.1.10:8795", client=("192.168.1.20", 50000))
    assert lan.post("/origin-handoff/take", json={"secret": secret}).status_code == 403
    assert _local(client).post("/origin-handoff/take", json={"secret": secret}).json() == {"items": {"a": "b"}}


def test_a_take_without_the_secret_gets_nothing_and_spends_nothing(client):
    """L-general-456: put and take needed no session, so any page or process
    on this computer could read the carried settings first."""
    local = _local(client)
    secret = local.post("/origin-handoff/put", json={"items": {"a": "b"}}).json()["secret"]
    assert local.post("/origin-handoff/take").json() == {"items": {}}
    assert local.post("/origin-handoff/take", json={"secret": "guess"}).json() == {"items": {}}
    assert local.post("/origin-handoff/take", json={"secret": secret}).json() == {"items": {"a": "b"}}


# --- the page -----------------------------------------------------------------


def test_the_bridge_pulls_once_and_never_overwrites():
    js = (ROOT / "frontend" / "js" / "origin-bridge.js").read_text(encoding="utf-8")
    assert js.count("/origin-handoff/take") == 1
    assert 'localStorage.getItem(MARK)' in js and 'localStorage.setItem(MARK, "1")' in js
    assert "localStorage.getItem(key) === null" in js  # an existing value on the new origin wins
    assert r"(localhost|[a-z0-9-]{1,63}\.localhost)" in js  # the redirect target is loopback only


def test_the_bridge_page_is_served_and_not_part_of_the_boot_page(client):
    page = client.get("/origin-bridge.html")
    assert page.status_code == 200 and "/js/origin-bridge.js" in page.text
    assert "origin-bridge" not in (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")


# --- every opener uses the window host; localhost falls back to the bind address ---


def _loopback(monkeypatch, addrs, probe_ok=True):
    import socket

    probed: list = []

    launcher._LOCALHOST_VERDICT.clear()
    monkeypatch.delenv("TESSELLATE_LOCAL_NAME", raising=False)
    monkeypatch.setattr(socket, "getaddrinfo", lambda *a, **k: [(2, 1, 6, "", (a_, 0)) for a_ in addrs])

    import http.client

    class _Conn:
        def __init__(self, host, *a, **k):
            probed.append(host)

        def request(self, *a, **k):
            probed.append(k.get("headers", {}).get("Host"))
            if not probe_ok:
                raise OSError("refused")

        def getresponse(self):
            return type("R", (), {"status": 200})()

        def close(self):
            pass

    monkeypatch.setattr(http.client, "HTTPConnection", _Conn)
    return probed


def test_window_host_is_localhost_when_it_is_loopback_and_answers(monkeypatch):
    _loopback(monkeypatch, ["127.0.0.1", "::1"])
    assert launcher.window_host(8796) == "tessellate.localhost"


def test_the_probe_dials_the_ipv4_loopback_not_the_name(monkeypatch):
    """Windows resolves `localhost` to ::1 first, and the server binds 127.0.0.1
    only: a refused ::1 connect takes about 2 s there, so dialling the name
    timed out and the window fell back to 127.0.0.1 (owner log, v0.8.0). The
    probe dials the IPv4 loopback address the name resolves to, as the
    browser's own fallback does, and still asks for `localhost`."""
    probed = _loopback(monkeypatch, ["::1", "127.0.0.1"])
    assert launcher.window_host(8794) == "tessellate.localhost"
    assert probed == ["127.0.0.1", "tessellate.localhost:8794"]


def test_fallback_without_probing_when_localhost_has_no_ipv4_loopback(monkeypatch):
    probed = _loopback(monkeypatch, ["::1"])
    assert launcher.window_host(8793) == "127.0.0.1"
    assert probed == []  # nothing to dial: the server is not on ::1


def test_fallback_when_localhost_resolves_off_loopback(monkeypatch):
    _loopback(monkeypatch, ["10.1.2.3"])
    assert launcher.window_host(8797) == "127.0.0.1"
    assert launcher._window_url(8797) == "http://127.0.0.1:8797"


def test_fallback_when_the_probe_fails(monkeypatch):
    _loopback(monkeypatch, ["127.0.0.1"], probe_ok=False)
    assert launcher.window_host(8798) == "127.0.0.1"


def test_every_opener_uses_the_window_host(monkeypatch):
    src = (ROOT / "src" / "tessellate" / "__main__.py").read_text(encoding="utf-8")
    assert "page_host" not in src
    _loopback(monkeypatch, ["127.0.0.1"])
    opened = []
    import webbrowser

    monkeypatch.setattr(webbrowser, "open", lambda u, **k: opened.append(u))
    monkeypatch.setattr(launcher, "_existing_instance", lambda: ("live", type("R", (), {"port": 8799, "token": "t"})()))
    # The running copy hands the page a ticket through the door since 2026-12-26 (tests/test_launch_proof.py);
    # a copy too old to have any still gets the plain address, at the same host.
    from tessellate.core import instance_lock

    for tickets in (["T"], []):
        monkeypatch.setattr(instance_lock, "request_tickets", lambda running, t=tickets: t)
        assert launcher._capture() == 0
    assert opened == [
        "http://tessellate.localhost:8799/origin-bridge.html#here=T&capture",
        "http://tessellate.localhost:8799/capture.html",
    ]


def test_an_empty_second_put_keeps_the_held_set(client, _clock):
    """Review 5850946759: the bridge opened twice (a reload) sent an empty put that wiped the first."""
    local = _local(client)
    secret = local.post("/origin-handoff/put", json={"items": {"theme": "dark"}}).json()["secret"]
    kept = local.post("/origin-handoff/put", json={"items": {}})
    assert kept.json() == {"ok": True, "count": 0, "kept": 1}
    assert local.post("/origin-handoff/take", json={"secret": secret}).json() == {"items": {"theme": "dark"}}
    # Once the held set is past its window, an empty put replaces it as before.
    local.post("/origin-handoff/put", json={"items": {"zoom": "110"}})
    _clock["t"] += 10_000
    secret = local.post("/origin-handoff/put", json={"items": {}}).json()["secret"]
    _clock["t"] += 1
    assert local.post("/origin-handoff/take", json={"secret": secret}).json() == {"items": {}}


def test_the_bridge_page_draws_in_the_systems_colours_and_font(client):
    """L-general-627: it linked no stylesheet, so it showed the browser's serif on white, even in dark mode.
    L-general-587 (owner) settled which sheet: the splash's own, so the page wears the splash's colours
    and type (its dark scheme included) rather than a separate system-colours sheet."""
    page = client.get("/origin-bridge.html")
    assert '/css/00-tokens-shell.css' in page.text and 'class="boot-splash is-bridge"' in page.text
    css = client.get("/css/00-tokens-shell.css")
    assert css.status_code == 200 and "prefers-color-scheme: dark" in css.text and "system-ui" in css.text


def test_default_name_that_does_not_resolve_falls_back_to_localhost_then_the_ip(monkeypatch):
    """L-general-996: tessellate.localhost is the default; where it does not resolve the
    launch uses localhost, and where that fails too, 127.0.0.1."""
    import socket

    _loopback(monkeypatch, ["127.0.0.1"])

    def only_plain_localhost(name, *a, **k):
        if name != "localhost":
            raise socket.gaierror("no such name")
        return [(2, 1, 6, "", ("127.0.0.1", 0))]

    monkeypatch.setattr(socket, "getaddrinfo", only_plain_localhost)
    assert launcher.window_host(8801) == "localhost"
    monkeypatch.setattr(socket, "getaddrinfo", lambda *a, **k: (_ for _ in ()).throw(socket.gaierror("none")))
    assert launcher.window_host(8802) == "127.0.0.1"
