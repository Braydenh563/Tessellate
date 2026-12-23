"""Source text: the last test reads the scripts for the four switches, which only a browser could press. The rest ask
the server: goals, reminders, bookmarks and recordings are nodes on the Graph when their switch is on (L-general-5406)."""
from __future__ import annotations

import re
from pathlib import Path

import pytest

from tessellate.core import vault
from tessellate.core.database import Recording

ALL = "goal,reminder,bookmark,recording"


@pytest.fixture
def open_vault(session):
    vault.close()
    vault.create(session, "test-passphrase")
    session.commit()
    yield
    vault.close()


def _note(client, content: str) -> int:
    return client.post("/entries", json={"content": content}).json()["id"]


@pytest.fixture
def made(client, session) -> dict[str, int]:
    note = _note(client, "Harbor report")
    goal = client.post("/goals", json={"title": "Learn Spanish", "items": [{"text": "vocab"}]}).json()["id"]
    reminder = client.post("/reminders", json={"text": "Book the exam", "due_at": "2099-01-01T09:00:00Z", "entry_id": note}).json()["id"]
    bookmark = client.post("/bookmarks", json={"url": "https://example.org/es", "title": "Course"}).json()["id"]
    recording = Recording(title="Class one", filename="a.webm", entry_id=note)
    session.add(recording)
    session.commit()
    client.post(f"/goals/{goal}/links", json={"kind": "note", "id": note})
    client.post(f"/goals/{goal}/links", json={"kind": "bookmark", "id": bookmark})
    return {"note": note, "goal": goal, "reminder": reminder, "bookmark": bookmark, "recording": recording.id}


def _seal(client, note: int) -> None:
    sealed = client.post(f"/entries/{note}/privacy", json={"private": True})
    assert sealed.status_code == 200, sealed.text


def _graph(client, kept: str, more: str = "") -> tuple[dict[str, str], set[frozenset]]:
    body = client.get(f"/graph?kept={kept}{more}").json()
    nodes = {n["id"]: n["preview"] for n in body["nodes"] if n.get("type") in ALL.split(",")}
    return nodes, {frozenset((e["source"], e["target"])) for e in body["edges"] if e["kind"] == "kept"}


def test_each_kind_is_a_node_only_when_asked(client, made):
    assert _graph(client, "") == ({}, set())
    nodes, ties = _graph(client, ALL)
    goal, bookmark = f"goal:{made['goal']}", f"bookmark:{made['bookmark']}"
    assert nodes == {goal: "Learn Spanish", f"reminder:{made['reminder']}": "Book the exam", bookmark: "Course", f"recording:{made['recording']}": "Class one"}
    assert ties == {frozenset(pair) for pair in (
        (goal, made["note"]), (goal, bookmark), (f"reminder:{made['reminder']}", made["note"]), (f"recording:{made['recording']}", made["note"]))}
    assert set(_graph(client, "reminder,nonsense")[0]) == {f"reminder:{made['reminder']}"}


def test_a_thing_joined_to_nothing_on_the_map_is_left_out(client, made):
    """A bookmark linked from a goal alone is joined while goals are drawn, and to nothing when they are not."""
    assert _graph(client, "bookmark")[0] == {}
    client.post("/goals", json={"title": "Alone"})
    assert list(_graph(client, "goal")[0].values()) == ["Learn Spanish"]


def test_an_address_and_a_title_written_in_a_note_join_them(client, made):
    writer = _note(client, f"see [the goal](#/notes/goals/{made['goal']}), [it](#/library/links/{made['bookmark']}) and [[Class one]]")
    _, ties = _graph(client, ALL)
    for end in (f"goal:{made['goal']}", f"bookmark:{made['bookmark']}", f"recording:{made['recording']}"):
        assert frozenset((end, writer)) in ties, end


def test_a_document_joins_them_while_documents_are_drawn(client, made):
    document = client.post("/documents", json={"title": "Grammar", "content": "ser"}).json()["id"]
    client.post(f"/goals/{made['goal']}/links", json={"kind": "document", "id": document})
    tie = frozenset((f"goal:{made['goal']}", f"document:{document}"))
    assert tie not in _graph(client, ALL)[1]
    assert tie in _graph(client, ALL, "&include_documents=true")[1]


def test_nothing_private_or_binned_is_drawn_or_joined(client, made, open_vault):
    secret = _note(client, "Secret plan")
    client.post("/reminders", json={"text": "Hush", "due_at": "2099-01-01T09:00:00Z", "entry_id": secret})
    _seal(client, secret)
    client.delete(f"/bookmarks/{made['bookmark']}")
    nodes, ties = _graph(client, ALL)
    assert "Hush" not in str(nodes) and "Course" not in str(nodes)
    assert not any(secret in tie for tie in ties)
    client.delete(f"/goals/{made['goal']}")
    assert f"goal:{made['goal']}" not in _graph(client, ALL)[0]


def test_a_goal_linked_to_a_note_made_private_later_is_not_joined_to_it(client, made, open_vault):
    _seal(client, made["note"])
    _, ties = _graph(client, ALL)
    assert not any(made["note"] in tie for tie in ties)


def test_every_switch_reaches_the_server_the_defaults_and_the_page():
    root = Path(__file__).resolve().parents[1] / "frontend"
    js = {name: (root / f"js/{name}.js").read_text(encoding="utf-8") for name in ("graph", "graph-render", "graph-search", "graph-canvas", "graph-canvas-card")}
    page, listed = (root / "surfaces/graph.html").read_text(encoding="utf-8"), (root / "index.html").read_text(encoding="utf-8")
    assert '["goal", "reminder", "bookmark", "recording"].filter((kind) => on(`graph-${kind}s`))' in js["graph-render"]
    for kind in ALL.split(","):
        box = f"graph-{kind}s"
        assert f'id="{box}"' in page and f" {box} " in listed, box
        assert f'"{box}": false' in js["graph"] and f'"{box}"' in js["graph-search"], box
        #: A ring of its own, so a click never takes it for a note.
        assert re.search(rf"GC_KIND_DASH = \{{.*\b{kind}: ", js["graph-canvas"]), kind
        assert re.search(rf"GC_KEPT = \[[^\]]*\"{kind}\"", js["graph-canvas-card"]), kind
