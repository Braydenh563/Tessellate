"""Source text: one test reads the start files, which run on other systems than this one.

The page this launch opened proves it is on this computer (L-general-8503, core/launch_proof.py).

The owner, 2026-12-26: AdGuard's "Hide your IP address" put a made-up public address in `X-Forwarded-For` and
`X-Real-IP` on every request, the app's own window included, and the owner could not sign in on their own PC. The proof
is for that page alone: a tunnel, a device on the network, a stolen or spent link, a restart and another site's page are
all judged as they were.
"""

from __future__ import annotations

import os
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import pytest
from fastapi.testclient import TestClient

from tessellate import __main__ as launcher
from tessellate.api import routes_auth
from tessellate.core import deps, instance_lock, lantrust, launch_proof, netbind, pinstore

PASSWORD, PIN = "a long password here", "2468"
PORT = 8000
BLOCKER = {"X-Forwarded-For": "203.0.113.9", "X-Real-IP": "203.0.113.9"}


@pytest.fixture(autouse=True)
def _fresh(monkeypatch):
    now = {"t": 1000.0}
    monkeypatch.setattr(launch_proof, "_now", lambda: now["t"])
    monkeypatch.delenv("FORWARDED_ALLOW_IPS", raising=False)
    monkeypatch.delenv(launch_proof.CARRY_ENV, raising=False)
    #: No launcher here: with either set, /system/restart really restarts, which ends the test run.
    for name in ("TESSELLATE_DESKTOP", "TESSELLATE_LAUNCHED"):
        monkeypatch.delenv(name, raising=False)
    launch_proof.reset()
    yield now
    launch_proof.reset()


def _page(client, address="203.0.113.9", port=0, base=f"http://localhost:{PORT}", headers=BLOCKER) -> TestClient:
    """A page whose every request a filter marks: uvicorn gives the claimed address, with port 0, as the caller."""
    return TestClient(client.app, base_url=base, client=(address, port), headers=headers)


def _opened(client, **where) -> TestClient:
    page = _page(client, **where)
    assert page.post("/auth/here", json={"ticket": launch_proof.ticket()}).status_code == 204
    return page


def _here(page) -> bool:
    return page.get("/auth/status").json()["reset_here"]


class _Store(pinstore.Store):
    name = "fake"

    def __init__(self) -> None:
        self.items: dict[str, str] = {}

    def available(self) -> bool:
        return True

    def put(self, account: str, secret: str) -> None:
        self.items[account] = secret

    def get(self, account: str) -> str | None:
        return self.items.get(account)

    def delete(self, account: str) -> None:
        self.items.pop(account, None)


@pytest.fixture
def locked(client, request):
    """A notebook with a password and a PIN."""
    pinstore.set_store(_Store())
    request.addfinalizer(lambda: pinstore.set_store(None))
    request.addfinalizer(routes_auth._clear_unlock_failures)
    routes_auth._clear_unlock_failures()
    lantrust.set_flag(deps.get_config().data_dir, "ask_new_devices", False)
    local = TestClient(client.app, base_url=f"http://localhost:{PORT}", client=("127.0.0.1", 50000))
    token = local.post("/auth/setup", json={"password": PASSWORD}).json()["token"]
    said = local.post("/auth/pin", json={"pin": PIN, "current_password": PASSWORD}, headers={"X-Auth-Token": token})
    assert said.status_code == 200, said.text
    return client


# --- what it is for -------------------------------------------------------------------


def test_the_apps_own_page_signs_in_behind_an_ad_blocker(locked):
    page = _page(locked)
    assert not _here(page) and page.post("/auth/unlock", json={"password": PIN}).status_code != 200
    page = _opened(locked)
    status = page.get("/auth/status").json()
    assert status["reset_here"] and status["pin_here"] and status["marked"] == ""
    token = page.post("/auth/unlock", json={"password": PIN}).json()["token"]
    #: The rest of the app agrees: an act of the computer itself, and the session list.
    rows = page.get("/auth/sessions", headers={"X-Auth-Token": token}).json()["sessions"]
    assert [row["where"] for row in rows if row.get("current")] == ["this computer"]
    assert page.post("/system/restart", headers={"X-Auth-Token": token}).json() == {"restarting": False}


def test_with_sign_in_off_only_the_proven_page_gets_in_with_nothing_typed(locked):
    from tessellate.core import netbind

    deps.get_config().set_preference("ask_password_on_open", False)
    assert _opened(locked).get("/auth/status").json()["auto_session"] is True
    #: Marked with this computer's own address, as a proxy behind a tunnel here also is: a PIN or the password still.
    own = next(iter(netbind.lan_addresses()), None)
    for headers in (BLOCKER, *([{"X-Forwarded-For": own}] if own else [])):
        page = _page(locked, headers=headers)
        status, session = page.get("/auth/status").json(), page.post("/auth/auto-session")
        assert status["auto_session"] is False
        assert session.status_code == 403


def test_a_stranger_guessing_through_a_tunnel_does_not_lock_the_proven_page_out(locked):
    stranger, page = _page(locked), _opened(locked)
    for _ in range(12):
        stranger.post("/auth/unlock", json={"password": "wrong password"})
    assert page.post("/auth/unlock", json={"password": PASSWORD}).status_code == 200


# --- who it is not for ----------------------------------------------------------------


def test_without_the_proof_a_marked_request_is_judged_as_before(locked):
    for headers in (BLOCKER, {"Forwarded": "for=1.1.1.1"}, {"X-Forwarded-Host": "x.example"}):
        assert not _here(_page(locked, headers=headers))
        assert not _here(_page(locked, address="127.0.0.1", port=50000, headers=headers))


def test_a_stolen_cookie_is_nothing_off_loopback_or_at_another_name(locked):
    page = _opened(locked)
    stolen = {name: value for name, value in page.cookies.items() if name.startswith("memorymap_here_")}
    assert len(stolen) == 1

    def with_it(**where):
        thief = _page(locked, **where)
        for name, value in stolen.items():
            thief.cookies.set(name, value)
        return _here(thief)

    assert with_it()  # the control: the same browser
    assert not with_it(address="192.168.1.20", port=51000)  # a device on the network, header or not
    assert not with_it(address="192.168.1.20", port=51000, headers={})
    assert not with_it(base="https://notes.trycloudflare.com")  # a tunnel, at its own name
    assert not with_it(base=f"http://evil.example:{PORT}")  # DNS rebinding: its own name in Host


def test_a_stolen_link_buys_nothing_elsewhere_and_is_not_spent_there(locked):
    ticket = launch_proof.ticket()
    for where in (
        {"address": "192.168.1.20", "port": 51000},
        {"base": "https://notes.trycloudflare.com"},
        {"base": f"http://evil.example:{PORT}"},
    ):
        thief = _page(locked, **where)
        thief.post("/auth/here", json={"ticket": ticket})
        assert not thief.cookies and not _here(thief)
    page = _page(locked)
    page.post("/auth/here", json={"ticket": ticket})
    assert _here(page)


def test_a_ticket_works_once_for_two_minutes_and_only_as_minted(locked, _fresh):
    ticket = launch_proof.ticket()
    assert launch_proof.redeem(ticket[:-1]) is None and launch_proof.redeem("") is None
    assert launch_proof.redeem(ticket) and launch_proof.redeem(ticket) is None
    late = launch_proof.ticket()
    _fresh["t"] += launch_proof.TICKET_SECONDS + 1
    assert launch_proof.redeem(late) is None
    #: A ticket is not a proof, nor a proof a ticket.
    ticket = launch_proof.ticket()
    assert not launch_proof.proves(ticket)
    assert launch_proof.redeem(launch_proof.redeem(ticket) or "") is None


def test_a_configured_proxys_word_stands(locked, monkeypatch):
    page = _opened(locked)
    monkeypatch.setenv("FORWARDED_ALLOW_IPS", "127.0.0.1")
    assert not _here(page)


def test_a_page_of_another_site_can_neither_spend_a_ticket_nor_send_the_cookie(locked):
    page = _page(locked)
    ticket = launch_proof.ticket()
    for origin in ("https://evil.example", "null", f"http://localhost:{PORT + 1}"):
        refused = page.post("/auth/here", json={"ticket": ticket}, headers={"Origin": origin})
        assert refused.status_code == 403 and "set-cookie" not in refused.headers
    answer = page.post("/auth/here", json={"ticket": ticket}, headers={"Origin": f"http://localhost:{PORT}"})
    cookie = answer.headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=strict" in cookie and "path=/" in cookie
    assert "domain" not in cookie and "max-age" not in cookie and "expires" not in cookie
    assert answer.headers["cache-control"] == "no-store" and not answer.content


def test_a_wrong_ticket_is_told_nothing(client):
    wrong = _page(client).post("/auth/here", json={"ticket": "x" * 43})
    assert wrong.status_code == 204 and "set-cookie" not in wrong.headers


# --- one launch only --------------------------------------------------------------------


def test_nothing_of_a_launch_outlives_it(locked):
    page, waiting = _opened(locked), launch_proof.ticket()
    launch_proof.reset()  # a new process starts with empty tables
    launch_proof.take_carried()
    assert not _here(page) and launch_proof.redeem(waiting) is None


def test_a_restart_from_the_proven_page_hands_it_one_new_proof(locked, monkeypatch):
    from tessellate.api import routes_settings

    started = []
    monkeypatch.setenv("TESSELLATE_LAUNCHED", "1")
    monkeypatch.setattr(launch_proof, "take_carried", lambda: None)  # `_restart_or_stay`, after a start that failed
    monkeypatch.setattr(routes_settings, "_desktop_entry", lambda: type("E", (), {"restart_app": lambda: started.append(1)}))
    page = _opened(locked)
    old = dict(page.cookies)
    token = page.post("/auth/unlock", json={"password": PASSWORD}).json()["token"]
    said = page.post("/system/restart", headers={"X-Auth-Token": token})
    assert said.json() == {"restarting": True} and started
    name = next(one for one in old if one.startswith("memorymap_here_"))
    new = page.cookies[name]
    #: The next copy is handed a hash, never the cookie; this copy does not take the new one.
    assert new != old[name] and os.environ[launch_proof.CARRY_ENV] != new and new not in str(os.environ)
    assert not launch_proof.proves(new)
    monkeypatch.undo()


def test_the_next_launch_takes_the_carried_proof_once_and_the_old_one_never(monkeypatch):
    old = launch_proof.redeem(launch_proof.ticket())
    new = launch_proof.for_next_launch()
    launch_proof.reset()
    launch_proof.take_carried()
    assert launch_proof.proves(new) and not launch_proof.proves(old)
    assert launch_proof.CARRY_ENV not in os.environ
    launch_proof.reset()
    launch_proof.take_carried()
    assert not launch_proof.proves(new)
    monkeypatch.setenv(launch_proof.CARRY_ENV, "not a hash")
    launch_proof.take_carried()
    assert not launch_proof._proofs


# --- how each way of opening the app gets it ----------------------------------------------


def _said(url: str) -> dict:
    return parse_qs(urlsplit(url).fragment, keep_blank_values=True)


def test_the_ticket_is_only_ever_in_the_fragment():
    url = launcher._entry_url("http://localhost:8000?from=loading")
    parts = urlsplit(url)
    assert (parts.path, parts.query) == (launch_proof.DOOR, "from=loading")
    assert launch_proof.redeem(_said(url)["here"][0])
    #: The carry-over page crosses two hosts, and a cookie does not: one ticket each.
    first = _said(launcher._entry_url("http://127.0.0.1:8000/origin-bridge.html?to=localhost"))
    assert launch_proof.redeem(first["here"][0]) and launch_proof.redeem(first["then"][0])


def test_a_second_launch_gets_tickets_only_with_the_lock_files_token(client, monkeypatch):
    monkeypatch.setattr(instance_lock, "current_token", lambda: "the-token")
    page = _page(client)
    assert page.post("/instance/tickets").status_code == 403
    assert page.post("/instance/tickets", headers={"X-Instance-Token": "another"}).status_code == 403
    tickets = page.post("/instance/tickets", headers={"X-Instance-Token": "the-token"}).json()["tickets"]
    assert len(tickets) == 2 and all(map(launch_proof.redeem, tickets))


def _running(monkeypatch, tickets):
    lock = instance_lock.LockInfo(pid=1, port=PORT, token="t", started=0.0)
    monkeypatch.setattr(instance_lock, "request_tickets", lambda asked: list(tickets) if asked is lock else [])
    monkeypatch.setattr(launcher, "_existing_instance", lambda: ("live", lock))
    monkeypatch.setattr(launcher, "window_host", lambda port=None: "localhost")
    monkeypatch.setattr(instance_lock, "wait_until_answering", lambda *a, **k: True)
    opened = []
    monkeypatch.setattr("webbrowser.open", lambda url, **k: opened.append(url))
    return lock, opened


def test_capture_and_the_start_files_tab_carry_one(monkeypatch, tmp_path):
    lock, opened = _running(monkeypatch, ["one", "two"])
    monkeypatch.setenv("TESSELLATE_DATA_DIR", str(tmp_path))
    instance_lock.write_lock(instance_lock.lock_path(tmp_path), lock)
    monkeypatch.setattr(instance_lock, "read_lock", lambda path: lock)
    assert launcher._capture() == 0 and launcher._open_tab("http://localhost:8000") == 0
    assert opened == [
        "http://localhost:8000/origin-bridge.html#here=one&capture",
        "http://localhost:8000/origin-bridge.html#here=one",
    ]
    #: Another notebook's copy on that port, or a copy too old to have tickets: the plain address, as before.
    assert launcher._open_tab("http://localhost:8001") == 0 and opened[-1] == "http://localhost:8001"
    monkeypatch.setattr(instance_lock, "request_tickets", lambda asked: [])
    assert launcher._open_tab("http://localhost:8000") == 0 and opened[-1] == "http://localhost:8000"


def test_the_lock_file_that_gives_tickets_is_the_persons_own(tmp_path):
    instance_lock.write_lock(tmp_path / "instance.lock", instance_lock.new_lock(PORT))
    if os.name == "posix":
        assert (tmp_path / "instance.lock").stat().st_mode & 0o077 == 0


def test_the_door_takes_no_address_from_its_link():
    """Source text: the page has no test of its own in node; what it must not do is go where a link says."""
    js = (Path(__file__).resolve().parents[1] / "frontend/js/origin-bridge.js").read_text(encoding="utf-8")
    assert 'go(said.has("capture") ? "/capture.html" : ' in js
    assert js.index("history.replaceState(") < js.index('post("/auth/here"')


def test_the_start_files_open_the_tab_through_the_launcher():
    """Source text: neither script can run here as it does on a desktop."""
    root = Path(__file__).resolve().parents[1]
    for name in ("start.bat", "start.sh"):
        text = (root / name).read_text(encoding="utf-8")
        assert text.count("-m tessellate --open-tab") == 2, name
        assert "webbrowser.open" not in text and "sleep 3\n" not in text, name


def test_the_loopback_names_are_one_list():
    assert netbind.LOOPBACK in netbind.LOOPBACK_NAMES
