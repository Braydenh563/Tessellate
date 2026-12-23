"""Two real notebooks, two data folders, over HTTPS: a clock that is out, a connection lost in the middle, the same note
changed on both, a delete against an edit, and a backup put back (LEDGER L-general-3385)."""

from __future__ import annotations

import sqlite3

import pytest

from tests.test_sync_lan import PASSWORDS, Server, _texts, two_computers  # noqa: F401


@pytest.fixture()
def paired(two_computers):  # noqa: F811
    a, b = two_computers
    pair_with(a, b), pair_with(b, a)
    return a, b


def pair_with(here: Server, there: Server) -> None:
    for _ in range(2):  # the first names the certificate
        _, got = here.call("POST", "/sync/pair", {"address": f"127.0.0.1:{there.port}", "password": PASSWORDS[there.name]})
    assert got["paired"] is True and got["error"] == "", got


def write(server: Server, words: str) -> int:
    status, made = server.call("POST", "/entries", {"content": words})
    assert status in (200, 201), made
    return made["id"]


def ids(server: Server) -> dict[str, int]:
    return {e["content"]: e["id"] for e in server.call("GET", "/entries?limit=50")[1]}


def change(server: Server, old: str, new: str) -> None:
    assert server.call("PUT", f"/entries/{ids(server)[old]}", {"content": new})[0] == 200


def drop(server: Server, words: str) -> None:
    assert server.call("DELETE", f"/entries/{ids(server)[words]}")[0] in (200, 204)


def sync(*servers: Server) -> dict:
    for server in servers:
        _, done = server.call("POST", "/sync/now")
        assert done["error"] == "", done
    return done


def shift(server: Server, hours: int) -> None:
    """What this server wrote so far carries the time of a clock that is `hours` out."""
    with sqlite3.connect(server.data / "tessellate.db") as db:
        db.execute("UPDATE entries SET created_at = datetime(created_at, ?), updated_at = datetime(updated_at, ?)", (f"{hours} hours",) * 2)


def anywhere(server: Server, words: str) -> bool:
    with sqlite3.connect(server.data / "tessellate.db") as db:
        return any(words in line for line in db.iterdump())


def test_one_note_changed_on_both_with_a_clock_out_loses_no_words(paired):
    a, b = paired
    write(a, "The plan"), write(a, "Ring the plumber")
    sync(b)
    change(a, "The plan", "The plan, from the first")
    shift(a, 5)
    change(b, "The plan", "The plan, from the second")
    drop(a, "Ring the plumber")
    change(b, "Ring the plumber", "Ring the plumber on Monday")
    sync(b, a, b, a)
    assert _texts(a) == _texts(b)
    for server, words in ((a, "from the first"), (b, "from the second"), (a, "on Monday"), (b, "on Monday")):
        assert anywhere(server, words), (server.name, words)  # whoever wrote them still has them


def test_a_connection_lost_in_the_middle_is_picked_up(paired):
    a, b = paired
    for n in range(3):
        write(a, f"Note {n}")
    assert a.call("POST", "/documents", {"title": "Boiler", "content": "Service in March"})[0] == 201
    a.proc.kill()
    a.proc.wait(timeout=10)
    _, done = b.call("POST", "/sync/now")
    assert done["error"] and _texts(b) == []
    a.start()
    a.wait()
    sync(b, b)
    assert _texts(b) == ["Note 0", "Note 1", "Note 2"]
    assert [d["title"] for d in b.call("GET", "/documents")[1]] == ["Boiler"]


def test_a_backup_put_back_gets_its_own_later_notes_from_the_other(paired):
    a, b = paired
    write(a, "Before"), write(a, "Deleted after"), write(a, "Deleted before")
    sync(b)
    drop(a, "Deleted before")
    status, made = a.call("POST", "/backups")
    assert status == 201, made
    write(a, "After"), change(a, "Before", "Before, then changed"), drop(a, "Deleted after")
    assert a.call("POST", "/documents", {"title": "Boiler", "content": "Service in March"})[0] == 201
    sync(b)
    assert _texts(b) == ["After", "Before, then changed"]
    status, back = a.call("POST", "/backups/restore", {"name": made["name"]})
    assert status == 200, back
    a.token = a.call("POST", "/auth/unlock", {"password": PASSWORDS["a"]})[1]["token"]
    assert _texts(a) == ["Before", "Deleted after"]
    pair_with(b, a)  # a restore signs every other computer out
    fresh = write(a, "Written since")
    sync(b)
    assert "Written since" in _texts(b) and "After" in _texts(b), "the new note did not land on the lost one"
    sync(a, a)
    assert _texts(a) == ["After", "Before, then changed", "Deleted after", "Written since"]
    assert ids(a)["Written since"] == fresh
    assert [d["title"] for d in a.call("GET", "/documents")[1]] == ["Boiler"]
    sync(b, a, b, a)
    assert _texts(a) == ["After", "Before, then changed", "Deleted after", "Written since"], "and none comes twice"
    assert len(b.call("GET", "/documents")[1]) == 1


def test_a_note_and_a_board_moved_into_a_private_space_leave_the_other_computer(paired):
    """Over the real passes and keys: the words, the drawing on the board and the note placed on it all go."""
    a, b = paired
    note, plan = write(a, "The safe is 4417"), a.call("POST", "/whiteboard/boards", {"name": "The plan 4417"})[1]["id"]
    write(a, "Ring the plumber")
    drawn = {"board_id": plan, "data": '{"type": "text", "text": "turn left 4417", "points": [[0, 0], [9, 9]]}'}
    assert a.call("POST", "/whiteboard/sketches", drawn)[0] in (200, 201)
    assert a.call("POST", "/whiteboard/nodes", {"board_id": plan, "entry_id": note})[0] in (200, 201)
    sync(b)
    assert anywhere(b, "turn left 4417") and anywhere(b, "The safe is 4417")
    status, made = a.call("POST", "/spaces", {"name": "Vault", "icon": "ph-lock", "is_private": True})
    assert status in (200, 201), made
    assert a.call("POST", "/private-spaces/unlock", {"secret": PASSWORDS["a"]})[0] == 200
    status, moved = a.call("POST", f"/spaces/{made['id']}/move-notes", {"ids": [note, plan]})
    assert status == 200, moved
    sync(b)
    assert _texts(b) == ["Ring the plumber"]
    assert not anywhere(b, "4417")
    sync(a, b)
    assert not anywhere(b, "4417") and not anywhere(a, "4417")


def test_a_note_moved_into_a_private_space_where_it_came_to_keeps_its_one_copy(paired):
    """B's private space is locked at the next sync: B still knows its copy, and A's later edit makes no readable second."""
    a, b = paired
    write(a, "The safe is 4417")
    sync(b)
    copy = ids(b)["The safe is 4417"]
    made = b.call("POST", "/spaces", {"name": "Vault", "icon": "ph-lock", "is_private": True})[1]
    assert b.call("POST", "/private-spaces/unlock", {"secret": PASSWORDS["b"]})[0] == 200
    assert b.call("POST", f"/spaces/{made['id']}/move-notes", {"ids": [copy]})[0] == 200
    assert b.call("POST", "/private-spaces/lock", {})[0] == 200
    change(a, "The safe is 4417", "The safe is 4417 now")
    sync(b)
    with sqlite3.connect(b.data / "tessellate.db") as db:
        assert db.execute("SELECT COUNT(*) FROM entries").fetchone() == (1,)
    assert not anywhere(b, "4417")
    sync(a)
    assert not anywhere(a, "4417"), "shut away there after it was shared: sealed here too"
    with sqlite3.connect(a.data / "tessellate.db") as db:
        assert db.execute("SELECT is_private FROM entries").fetchall() == [(1,)], "and never deleted"
