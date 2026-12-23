"""A thing's name on another thing is a way in to it (L-general-3325, 3326): the row says what it is called, and what
is opened is that one, not the tab it is kept in."""
from __future__ import annotations

import json
import shutil
import subprocess
from datetime import timedelta
from pathlib import Path

import pytest

from tessellate.ai import day_digest
from tessellate.core import deps
from tessellate.core.database import Reminder
from tests._clock import SUITE_NOW

FRONTEND = Path(__file__).resolve().parents[1] / "frontend"


def _feed(client) -> dict:
    kinds = "document,board,reminder,goal,bookmark,contact,recording"
    return {(row["entity_type"], row["entity_id"]): row["name"] for row in client.get("/events", params={"entity_type": kinds}).json()["items"]}


def test_recent_activity_names_every_kind_it_lists(client):
    made = {
        ("document", client.post("/documents", json={"title": "Menu", "content": "x"}).json()["id"]): "Menu",
        ("bookmark", client.post("/bookmarks", json={"url": "https://example.com/a", "title": "Example"}).json()["id"]): "Example",
        ("contact", client.post("/contacts", json={"name": "Ada Byron"}).json()["id"]): "Ada Byron",
        ("reminder", client.post("/reminders", json={"text": "Water tulips", "due_at": "2099-01-05T10:00:00"}).json()["id"]): "Water tulips",
    }
    feed = _feed(client)
    assert {key: feed.get(key) for key in made} == made


def test_a_private_contact_is_not_named(client, unlocked_vault):
    made = client.post("/contacts", json={"name": "Dr Secret", "is_private": True})
    assert made.status_code < 300, made.text
    #: And one made private after the log had named it.
    later = client.post("/contacts", json={"name": "Dr Later"}).json()["id"]
    made_private = client.post(f"/contacts/{later}/privacy", json={"private": True})
    assert made_private.status_code == 200
    assert not {"Dr Secret", "Dr Later"} & set(_feed(client).values())


def test_a_file_says_the_note_it_is_on(client):
    note = client.post("/entries", json={"content": "# Lease papers\nsigned"}).json()["id"]
    got = client.post(f"/entries/{note}/files", files={"file": ("lease.txt", b"rent 900", "text/plain")})
    assert got.status_code < 300, got.text
    row = next(i for i in client.get("/library").json()["items"] if i["kind"] == "file")
    assert (row["entry_id"], row["note_title"]) == (note, "Lease papers")


def test_each_count_in_the_days_digest_opens_its_first_reminder(session):
    now = SUITE_NOW.replace(hour=14, tzinfo=None)
    rows = [Reminder(text="Late", due_at=now - timedelta(days=2)), Reminder(text="Today", due_at=now + timedelta(hours=1)), Reminder(text="Next week", due_at=now + timedelta(days=6))]
    session.add_all(rows)
    session.commit()
    due = next(line for line in day_digest.compose(session, SUITE_NOW.replace(hour=14))["lines"] if line["part"] == "due" and line["kind"] == "count")
    assert due["opens"] == [rows[1].id, rows[0].id] and len(due["links"]) == 2


def test_the_welcome_fact_opens_the_first_reminder_due(client):
    from tessellate.api.chat_welcome import welcome_card

    now = SUITE_NOW.replace(hour=9, minute=0)
    with deps.get_db().session() as session:
        rows = [Reminder(text=text, due_at=now.replace(hour=hour, tzinfo=None)) for text, hour in (("Shop", 16), ("Dentist", 11))]
        session.add_all(rows)
        session.commit()
        first = rows[1].id
        card = welcome_card(session, now, ())
    assert card["opens"] == {"kind": "reminder", "id": first}, card


@pytest.mark.skipif(shutil.which("node") is None, reason="needs node")
@pytest.mark.parametrize("open_window", [True, False])
def test_a_reminders_notification_opens_that_reminder(open_window):
    script = f"""
      const heard = {{}}, did = [];
      const page = {{ url: "http://x/", focus: async () => did.push("focus"), postMessage: (m) => did.push(m) }};
      globalThis.self = {{ addEventListener: (n, f) => (heard[n] = f), location: {{ origin: "http://x", href: "http://x/sw.js" }},
        clients: {{ matchAll: async () => {json.dumps(open_window)} ? [page] : [], openWindow: async (u) => did.push(u) }} }};
      globalThis.caches = {{}};
      eval(require("fs").readFileSync({json.dumps(str(FRONTEND / "sw.js"))}, "utf8"));
      let wait;
      heard.notificationclick({{ action: "", notification: {{ data: {{ id: 7 }}, close() {{}} }}, waitUntil: (p) => (wait = p) }});
      wait.then(() => console.log(JSON.stringify(did)));
    """
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=False)
    assert out.returncode == 0, out.stderr[-600:]
    assert json.loads(out.stdout) == (["focus", {"type": "reminders-open", "id": 7}] if open_window else ["/#/reminders/7"])
