"""A goal and its steps link to every kind of thing, not notes alone (L-general-5404)."""
from __future__ import annotations

import pytest

from tessellate.core.database import Document, Recording


@pytest.fixture
def goal(client) -> dict:
    return client.post("/goals", json={"title": "Learn Spanish", "items": [{"text": "vocab"}, {"text": "verbs"}]}).json()


@pytest.fixture
def things(client, session) -> dict[str, int]:
    """One of each kind, by the name the picker and the address give it."""
    recording = Recording(title="Class one", filename="a.webm")
    session.add(recording)
    session.commit()
    made = client.post("/media/upload", files={"file": ("menu.png", b"\x89PNG\r\n\x1a\n" + b"0" * 64, "image/png")}).json()
    return {
        "note": client.post("/entries", json={"content": "Harbor report"}).json()["id"],
        "document": client.post("/documents", json={"title": "Grammar", "content": "ser and estar"}).json()["id"],
        "board": client.post("/whiteboard/boards", json={"name": "Wall"}).json()["id"],
        "bookmark": client.post("/bookmarks", json={"url": "https://example.org/es", "title": "Course"}).json()["id"],
        "contact": client.post("/contacts", json={"name": "Ana Ruiz"}).json()["id"],
        "reminder": client.post("/reminders", json={"text": "Book the exam", "due_at": "2099-01-01T09:00:00Z"}).json()["id"],
        "goal": client.post("/goals", json={"title": "Move to Madrid"}).json()["id"],
        "recording": recording.id,
        "image": made["id"],
    }


NAMES = {"note": "Harbor report", "document": "Grammar", "board": "Wall", "bookmark": "Course", "contact": "Ana Ruiz",
         "reminder": "Book the exam", "goal": "Move to Madrid", "recording": "Class one", "image": "menu.png"}


def _linked(client, goal_id: int) -> list[dict]:
    return next(row for row in client.get("/goals?state=all").json()["goals"] if row["id"] == goal_id)["linked"]


def _link(client, goal: dict, kind: str, row_id: int, item: int | None = None):
    return client.post(f"/goals/{goal['id']}/links", json={"kind": kind, "id": row_id, "item_id": item})


def test_a_goal_links_to_each_kind_and_names_it(client, goal, things):
    for kind, row_id in things.items():
        assert _link(client, goal, kind, row_id).json() == {"linked": True}, kind
        assert _link(client, goal, kind, row_id).json() == {"linked": False}, "twice is one link"
    assert {row["kind"]: row["title"] for row in _linked(client, goal["id"])} == NAMES
    for kind, row_id in things.items():
        goal_id = goal["id"]
        taken = client.delete(f"/goals/{goal_id}/links/{kind}/{row_id}")
        assert taken.json() == {"unlinked": True}, kind
    assert _linked(client, goal["id"]) == []


def test_a_link_can_be_a_steps(client, goal, things):
    step = goal["items"][1]["id"]
    _link(client, goal, "document", things["document"], step)
    assert _linked(client, goal["id"]) == [{"kind": "document", "id": things["document"], "title": "Grammar", "item_id": step}]
    client.delete(f"/goals/{goal['id']}/links/document/{things['document']}")
    assert len(_linked(client, goal["id"])) == 1, "the goal's own link is another one"
    client.delete(f"/goals/{goal['id']}/items/{step}")
    assert _linked(client, goal["id"]) == []


def test_what_is_not_there_is_refused(client, goal, things):
    assert _link(client, goal, "document", 9999).status_code == 404
    assert _link(client, goal, "document", things["document"], 9999).status_code == 404
    assert _link(client, goal, "goal", goal["id"]).status_code == 422
    missing = client.post("/goals/9999/links", json={"kind": "note", "id": things["note"]})
    assert missing.status_code == 404


def test_the_thing_says_which_goal_points_at_it(client, goal, things):
    for kind, row_id in things.items():
        _link(client, goal, kind, row_id)
    where = {
        "note": f"/entries/{things['note']}/references", "bookmark": f"/bookmarks/{things['bookmark']}/named-in",
        "reminder": f"/references/reminder/{things['reminder']}", "goal": f"/references/goal/{things['goal']}",
        "recording": f"/references/recording/{things['recording']}",
    }
    for kind, path in where.items():
        assert [(row["kind"], row["id"]) for row in client.get(path).json()["items"]] == [("goal", goal["id"])], kind
    contact = client.get(f"/contacts/{things['contact']}").json()
    assert [(row["kind"], row["id"]) for row in contact["mentioned_in"]] == [("goal", goal["id"])]
    links = client.get(f"/documents/{things['document']}/backlinks").json()["links"]
    assert [(row["kind"], row["id"], row["title"]) for row in links] == [("goal", goal["id"], "Learn Spanish")]


def test_a_binned_or_private_thing_is_not_named(client, session, goal, things):
    for kind in ("document", "bookmark", "reminder"):
        _link(client, goal, kind, things[kind])
    client.delete(f"/bookmarks/{things['bookmark']}")
    session.get(Document, things["document"]).is_private = True
    session.commit()
    assert [row["kind"] for row in _linked(client, goal["id"])] == ["reminder"]
    assert _link(client, goal, "document", things["document"], goal["items"][0]["id"]).status_code == 404
    client.post(f"/bin/bookmark/{things['bookmark']}/restore")
    assert [row["kind"] for row in _linked(client, goal["id"])] == ["bookmark", "reminder"]


def test_undo_and_the_bin_keep_the_links_and_a_purge_drops_them(client, session, goal, things):
    from sqlalchemy import func, select
    from tessellate.core.database import GoalLink
    from tessellate.repo import goals

    step = goal["items"][0]["id"]
    _link(client, goal, "contact", things["contact"], step)
    _link(client, goal, "note", things["note"])
    whole = client.delete(f"/goals/{goal['id']}").json()
    back = client.post("/goals", json=whole)
    assert back.status_code == 201
    assert {row["kind"] for row in _linked(client, goal["id"])} == {"contact", "note"}
    client.delete(f"/goals/{goal['id']}")
    client.delete(f"/goals/{goal['id']}/purge")
    assert session.scalar(select(func.count(GoalLink.id))) == 0
    #: Undo of a deletion for good (a backup's copy) makes it again, its links with it.
    again = goals.create(session, whole["title"], items=whole["items"], restore=whole)
    session.commit()
    rows = _linked(client, again.id)
    assert {(row["kind"], row["item_id"]) for row in rows} == {("note", None), ("contact", goals.items_of(session, again.id)[0].id)}


@pytest.mark.parametrize(("name", "kind", "word"), [("Grammar", "document", "document"), ("Wall", "board", "whiteboard"), ("Course", "bookmark", "bookmark"), ("Ana Ruiz", "contact", "contact")])
def test_chat_links_and_unlinks_each_kind_by_its_name(client, session, goal, things, name, kind, word):
    from datetime import datetime

    from tessellate.ai import acts

    def do(sentence: str) -> dict:
        planned = acts.preview(session, acts.parse(sentence, datetime(2026, 12, 23, 9)))
        return acts.run(session, planned["card"]["steps"])

    do(f"link the {name} {word} to vocab on the Learn Spanish goal")
    assert _linked(client, goal["id"]) == [{"kind": kind, "id": things[kind], "title": name, "item_id": goal["items"][0]["id"]}]
    done = do(f"unlink the {name} {word} from vocab on the Learn Spanish goal")
    assert _linked(client, goal["id"]) == []
    acts.run(session, done["undo"])
    assert [row["id"] for row in _linked(client, goal["id"])] == [things[kind]]


def test_undo_of_a_removed_step_puts_its_links_back(client, goal, things):
    step = goal["items"][0]["id"]
    _link(client, goal, "note", things["note"], step)
    _link(client, goal, "bookmark", things["bookmark"], step)
    gone = client.delete(f"/goals/{goal['id']}/items/{step}").json()
    client.post(f"/goals/{goal['id']}/items", json=gone)
    assert {(row["kind"], row["item_id"]) for row in _linked(client, goal["id"])} == {("note", step), ("bookmark", step)}
