"""L-general-7806: a read-only, revocable calendar link to a space's reminders."""

from __future__ import annotations

import logging

import pytest

from tessellate.core import deps, ics_import, logbuffer, netbind, reminder_feed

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


def test_a_private_documents_reminder_stays_out(client, unlocked_vault):
    from tessellate.core.database import Document

    _lan(True)
    doc = client.post("/documents", json={"title": "Plan", "content": "x"}).json()
    _remind(client, "Send the wombat plan", document_id=doc["id"])
    path = _link(client)
    text = client.get(path).text
    assert "wombat" in text
    with deps.get_db().session() as session:
        session.get(Document, doc["id"]).is_private = True
        session.commit()
    text = client.get(path).text
    assert "wombat" not in text


def test_a_space_made_private_loses_its_link_for_good(client, unlocked_vault):
    """Not only while it is private: made ordinary again, the old address would answer once more."""
    _lan(True)
    space = client.post("/spaces", json={"name": "Allotment"}).json()["id"]
    path = _link(client, headers={"X-Workspace-ID": space})
    assert _status(client, path) == 200
    hidden = client.put(f"/spaces/{space}/private", json={"private": True})
    assert hidden.status_code == 200
    assert _status(client, path) == 404
    assert reminder_feed.token_for(deps.get_config(), space) == ""


@pytest.mark.parametrize("ends", ["lock everywhere", "another sign-in ended"])
def test_a_link_ends_with_the_other_lasting_permissions(client, ends):
    from tessellate.api import routes_auth

    _lan(True)
    path = _link(client)
    if ends == "lock everywhere":
        locked = client.post("/auth/lock-all")
        assert locked.status_code == 200
    else:
        routes_auth.end_every_session()
    assert _status(client, path) == 404


def test_every_way_to_end_the_tool_links_ends_the_calendar_links():
    """One place ends them all, so the next lasting permission cannot be missed at one of five."""
    from pathlib import Path

    from tessellate.api import routes_auth

    calls = [f.name for f in Path(routes_auth.__file__).parent.glob("*.py") if "mcp_clients.revoke_all()" in f.read_text(encoding="utf-8")]
    assert calls == ["routes_auth.py"]


def test_repeats_and_whole_days_come_through_the_link_whole(client):
    """The app's own import reads the followed file back as it stands: rule, last day and days without a time."""
    _lan(True)
    rules = {"Bins": "FREQ=WEEKLY;INTERVAL=2;BYDAY=WE;UNTIL=20990630", "Rent": "monthly", "Once": "none"}
    for text, rule in rules.items():
        _remind(client, text, recurring=rule)
    _remind(client, "Away", kind="event", due_at="2099-03-04T00:00:00Z", end_at="2099-03-06T00:00:00Z")
    text = client.get(_link(client)).text
    assert "DTSTART;VALUE=DATE:20990304" in text and "DTEND;VALUE=DATE:20990307" in text
    read = {event.text: event for event in ics_import.read(text).events}
    assert {name: read[name].recurring for name in rules} == rules
    assert all(event.own_id and not event.excluded and not event.once for event in read.values())


def test_a_restored_backup_does_not_bring_a_stopped_link_back(client):
    """The full backup carries the settings of its day, the link's serial among them."""
    _lan(True)
    stopped = _link(client)
    bundle = client.post("/backups/bundle", json={}).content
    in_use = _link(client)
    done = client.post("/backups/bundle/restore", files={"file": ("tessellate-backup.zip", bundle)})
    assert done.status_code == 200, done.text
    _lan(True)
    assert (_status(client, stopped), _status(client, in_use)) == (404, 404)
    assert reminder_feed.PREF not in done.text
