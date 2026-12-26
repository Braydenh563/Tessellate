"""Two real notebooks, two data folders, over HTTPS: a clock that is out, a connection lost in the middle, the same note
changed on both, a delete against an edit, and a backup put back (LEDGER L-general-3385)."""

from __future__ import annotations

import socket
import sqlite3
import threading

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
    """Whether the whole file holds `words`: letters past f, for four digits turn up by chance in a salt or a time."""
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


class Relay:
    """A wire between two computers that breaks on purpose: call `cut_at` (counted from 0) gets half its reply."""

    def __init__(self, port: int) -> None:
        self.to, self.seen, self.cut_at, self.name = port, 0, -1, "a"
        self.door = socket.create_server(("127.0.0.1", 0))
        self.port = self.door.getsockname()[1]
        threading.Thread(target=self._take, daemon=True).start()

    def _take(self) -> None:
        while True:
            try:
                near = self.door.accept()[0]
            except OSError:
                return
            far, cut = socket.create_connection(("127.0.0.1", self.to)), self.seen == self.cut_at
            self.seen += 1
            asked = threading.Event()
            threading.Thread(target=self._up, args=(near, far, asked), daemon=True).start()
            threading.Thread(target=self._down, args=(far, near, asked, cut), daemon=True).start()

    @staticmethod
    def _up(near: socket.socket, far: socket.socket, asked: threading.Event) -> None:
        sent = 0
        try:
            while data := near.recv(65536):
                far.sendall(data)
                sent += 1
                if sent == 2:  # the hello, then the request
                    asked.set()
            far.shutdown(socket.SHUT_WR)
        except OSError:
            pass  # the other thread closed the line first: a cut is what is being tested

    @staticmethod
    def _down(far: socket.socket, near: socket.socket, asked: threading.Event, cut: bool) -> None:
        reply = b""
        try:
            while True:
                far.settimeout(0.4 if reply else None)
                try:
                    data = far.recv(65536)
                except TimeoutError:
                    data = b""  # the reply is all here
                if cut and asked.is_set():
                    reply += data
                if not data:
                    break
                if not (cut and asked.is_set()):
                    near.sendall(data)
            near.sendall(reply[: len(reply) // 2])
        except OSError:
            pass  # either end hung up: both are closed below
        for end in (near, far):  # a close alone waits for the other thread's read
            try:
                end.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass  # already shut from the far side
            end.close()


def test_a_pull_cut_half_way_through_any_reply_loses_and_doubles_nothing(paired):
    """L-general-5403: the wire breaks inside each call of a pull in turn, between two running servers."""
    a, b = paired
    relay = Relay(a.port)
    pair_with(b, relay)
    write(a, "Ring the plumber"), write(a, "The old plan")
    assert a.call("POST", "/documents", {"title": "Boiler", "content": "Service in March"})[0] == 201
    cuts = 0
    while True:
        write(a, f"Written before cut {cuts}")
        had, relay.seen, relay.cut_at = _texts(b), 0, cuts
        _, done = b.call("POST", "/sync/now")
        if relay.seen <= cuts:
            break  # the whole pull makes fewer calls than that
        cuts += 1
        assert done["error"], f"call {cuts} was cut and nothing said so"
        got = _texts(b)
        assert got == had or "nothing changed here" not in done["error"], (cuts, done["error"])
        assert len(got) == len(set(got)) and set(got) <= set(_texts(a))
        if cuts == 2:
            change(a, "The old plan", "The new plan")
    assert cuts >= 3, "a pull asks for its list, its items and its links"
    assert done["error"] == "" and _texts(b) == _texts(a)
    assert [d["title"] for d in b.call("GET", "/documents")[1]] == ["Boiler"]
    relay.cut_at = -1
    sync(b)
    assert _texts(b) == _texts(a)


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
    note, plan = write(a, "The safe is quillwort"), a.call("POST", "/whiteboard/boards", {"name": "The plan quillwort"})[1]["id"]
    write(a, "Ring the plumber")
    drawn = {"board_id": plan, "data": '{"type": "text", "text": "turn left quillwort", "points": [[0, 0], [9, 9]]}'}
    assert a.call("POST", "/whiteboard/sketches", drawn)[0] in (200, 201)
    assert a.call("POST", "/whiteboard/nodes", {"board_id": plan, "entry_id": note})[0] in (200, 201)
    sync(b)
    assert anywhere(b, "turn left quillwort") and anywhere(b, "The safe is quillwort")
    status, made = a.call("POST", "/spaces", {"name": "Vault", "icon": "ph-lock", "is_private": True})
    assert status in (200, 201), made
    assert a.call("POST", "/private-spaces/unlock", {"secret": PASSWORDS["a"]})[0] == 200
    status, moved = a.call("POST", f"/spaces/{made['id']}/move-notes", {"ids": [note, plan]})
    assert status == 200, moved
    sync(b)
    assert _texts(b) == ["Ring the plumber"]
    assert not anywhere(b, "quillwort")
    sync(a, b)
    assert not anywhere(b, "quillwort") and not anywhere(a, "quillwort")


def test_a_note_moved_into_a_private_space_where_it_came_to_keeps_its_one_copy(paired):
    """B's private space is locked at the next sync: B still knows its copy, and A's later edit makes no readable second."""
    a, b = paired
    write(a, "The safe is quillwort")
    sync(b)
    copy = ids(b)["The safe is quillwort"]
    made = b.call("POST", "/spaces", {"name": "Vault", "icon": "ph-lock", "is_private": True})[1]
    assert b.call("POST", "/private-spaces/unlock", {"secret": PASSWORDS["b"]})[0] == 200
    assert b.call("POST", f"/spaces/{made['id']}/move-notes", {"ids": [copy]})[0] == 200
    assert b.call("POST", "/private-spaces/lock", {})[0] == 200
    change(a, "The safe is quillwort", "The safe is quillwort now")
    sync(b)
    with sqlite3.connect(b.data / "tessellate.db") as db:
        assert db.execute("SELECT COUNT(*) FROM entries").fetchone() == (1,)
    assert not anywhere(b, "quillwort")
    sync(a)
    assert not anywhere(a, "quillwort"), "shut away there after it was shared: sealed here too"
    with sqlite3.connect(a.data / "tessellate.db") as db:
        assert db.execute("SELECT is_private FROM entries").fetchall() == [(1,)], "and never deleted"
