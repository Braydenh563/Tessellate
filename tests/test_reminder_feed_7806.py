"""L-general-7806: a read-only, revocable calendar link to a space's reminders."""

from __future__ import annotations

import logging

import pytest

from tessellate.core import deps, logbuffer, netbind, reminder_feed

DUE = "2099-03-04T09:00:00Z"


def _lan(on: bool) -> None:
    deps.get_config().set_preference(netbind.LAN_PREF, on)


def _remind(client, text: str, headers: dict | None = None, **more) -> dict:
    made = client.post("/reminders", json={"text": text, "due_at": DUE, **more}, headers=headers or {})
    assert made.status_code in (200, 201), made.text
    return made.json()


def _status(client, path: str, **more) -> int:
    got = client.get(path, **more)
    return got.status_code


def _link(client, headers: dict | None = None) -> str:
    made = client.post("/reminders/feed", headers=headers or {})
    assert made.status_code == 200, made.text
    return made.json()["path"]


def test_off_until_a_link_is_made(client):
    _lan(True)
    got = client.get("/reminders/feed")
    assert got.json() == {"on": False, "path": "", "network": True}
    assert _status(client, "/reminders/feed/anything.ics") == 404


def test_the_link_answers_only_while_network_access_is_on(client):
    _remind(client, "Water the plants")
    path = _link(client)
    _lan(False)
    assert _status(client, path) == 404
    _lan(True)
    got = client.get(path)
    assert got.status_code == 200
    assert got.headers["content-type"].startswith("text/calendar")
    assert got.headers["cache-control"] == "no-store"
    assert "SUMMARY:Water the plants" in got.text


def test_no_note_words_and_no_private_done_or_binned_reminders(client, unlocked_vault):
    _lan(True)
    note = client.post("/entries", json={"content": "Zanzibar budget details"}).json()
    _remind(client, "About the open note", entry_id=note["id"])
    secret = client.post("/entries", json={"content": "Quokka diagnosis"}).json()
    _remind(client, "Ring the quokka clinic", entry_id=secret["id"])
    got = client.post(f"/entries/{secret['id']}/privacy", json={"private": True})
    assert got.status_code == 200
    done = _remind(client, "Already finished")
    client.post(f"/reminders/{done['id']}/complete", json={})
    gone = _remind(client, "Thrown away")
    client.delete(f"/reminders/{gone['id']}")
    text = client.get(_link(client)).text
    assert "About the open note" in text
    for absent in ("Zanzibar", "Quokka", "quokka", "Already finished", "Thrown away"):
        assert absent not in text


def test_one_space_per_link_and_never_a_private_one(client, unlocked_vault):
    _lan(True)
    other = client.post("/spaces", json={"name": "Allotment"}).json()
    work = {"X-Workspace-ID": str(other["id"])}
    _remind(client, "Home thing")
    _remind(client, "Work thing", headers=work)
    home, at_work = _link(client), _link(client, headers=work)
    assert home != at_work
    got = client.get(home)
    assert "Work thing" not in got.text
    got = client.get(at_work)
    assert "Home thing" not in got.text
    got = client.get(at_work)
    assert "Work thing" in got.text
    got = client.post("/reminders/feed", headers={"X-Workspace-ID": "all"})
    assert got.status_code == 422

    from tessellate.core.database import Space

    with deps.get_db().session() as session:
        session.get(Space, str(other["id"])).is_private = True
        session.commit()
    assert _status(client, at_work) == 404
    got = client.post("/reminders/feed", headers=work)
    assert got.status_code in (403, 422, 423)


def test_a_new_link_and_turning_off_stop_the_old_one_at_once(client):
    _lan(True)
    first = _link(client)
    second = _link(client)
    assert first != second
    assert _status(client, first) == 404
    assert _status(client, second) == 200
    got = client.get("/reminders/feed")
    assert got.json() == {"on": True, "path": second, "network": True}
    got = client.delete("/reminders/feed")
    assert got.status_code == 200
    assert _status(client, second) == 404


def test_the_token_is_compared_in_constant_time(client, monkeypatch):
    _lan(True)
    path = _link(client)
    seen = []
    real = reminder_feed.hmac.compare_digest

    def spy(a, b):
        seen.append((a, b))
        return real(a, b)

    monkeypatch.setattr(reminder_feed.hmac, "compare_digest", spy)
    assert _status(client, path) == 200
    assert seen


@pytest.mark.parametrize("as_args", [True, False])
def test_the_token_never_reaches_a_log_line(as_args):
    path = "/reminders/feed/sEcReT-token_123.ics"
    if as_args:
        record = logging.LogRecord("uvicorn.access", 20, "", 0, '%s "GET %s" %d', ("h", path, 200), None)
    else:
        record = logging.LogRecord("x", 20, "", 0, f"GET {path} passed its deadline", (), None)
    logbuffer.TokenScrubFilter().filter(record)
    assert "sEcReT" not in record.getMessage()
    assert "/reminders/feed/[redacted]" in record.getMessage()
    assert "sEcReT" not in logbuffer.scrub_query_strings(path)


def test_a_binned_documents_reminder_stays_out(client):
    _lan(True)
    doc = client.post("/documents", json={"title": "Plan", "content": "x"}).json()
    _remind(client, "Send the wombat plan", document_id=doc["id"])
    path = _link(client)
    got = client.get(path)
    assert "wombat" in got.text
    got = client.delete(f"/documents/{doc['id']}")
    assert got.status_code in (200, 204)
    got = client.get(path)
    assert "wombat" not in got.text


def test_the_open_route_reads_no_space_header(client):
    _lan(True)
    path = _link(client)
    assert _status(client, path, headers={"X-Workspace-ID": "no-such-space"}) == 200


def test_a_deleted_spaces_link_stays_dead(client):
    _lan(True)
    made = client.post("/spaces", json={"name": "Allotment"}).json()
    space = {"X-Workspace-ID": str(made.get("id") or made.get("space", {}).get("id"))}
    path = _link(client, headers=space)
    got = client.delete(f"/spaces/{space['X-Workspace-ID']}")
    assert got.status_code == 200
    client.post("/spaces", json={"name": "Allotment"})
    assert _status(client, path) == 404


def test_the_token_stays_out_of_diagnostics():
    from tessellate.core import diagring

    assert diagring.route_of("/reminders/feed/sEcReT-token_123.ics") == "/reminders/feed/:token.ics"
