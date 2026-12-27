"""Kill the app at every step of an operation that writes, and look at what is left.

    PYTHONPATH=src:. .venv/bin/python scripts/kill_points.py [scenario ...] [--fail] [--every N]
    ... scripts/kill_points.py --from FOLDER      the first start on a notebook an older version wrote (password: PASSWORD)

One process is started per step: it works on its own copy of a small notebook,
and a hook ends it with SIGKILL at the Nth file or database write (`--fail`
raises "disk full" there instead, and the process goes on). A second look then
opens what is left as the next start would, and asks the questions in
`verdict`: does the file pass its check, is every word of before (or of after)
there, is every attached file whole. Nothing is timed and nothing is random, so
a step that loses something loses it on every run.

Linux and macOS only (`os.fork`). `tests/test_kill_points_1222.py` runs a
thinned set of the same steps.
"""

from __future__ import annotations

import errno
import hashlib
import json
import os
import re
import shutil
import signal
import sqlite3
import sys
import tempfile
import threading
import time
import traceback
from contextlib import closing
from pathlib import Path

WORDS = [f"soakword{i:02d} a line the owner wrote" for i in range(6)]
SECRET = "soaksecret a private line"
PASSWORD = "testpassword123"
#: Steps run side by side.
LANES = max(1, min(4, os.cpu_count() or 1))

#: Audit events that change a file. `open` counts only when it is for writing.
_FILE_EVENTS = {"os.rename", "os.remove", "os.truncate", "shutil.copyfile", "shutil.move", "os.rmdir"}


class Tripwire:
    """Counts writes under one folder and acts at the `at`th (0 only counts)."""

    def __init__(self, folder: Path, at: int, mode: str) -> None:
        self.folder, self.at, self.mode = str(folder), at, mode
        self.count, self.armed, self.log = 0, False, []
        sys.addaudithook(self._audit)

    def _hit(self, what: str, make_error) -> None:  # noqa: ANN001
        self.count += 1
        self.log.append(what)
        if self.count != self.at:
            return
        if self.mode == "kill":
            os.kill(os.getpid(), signal.SIGKILL)
        self.armed = False
        raise make_error()

    def _audit(self, event: str, args: tuple) -> None:
        if not self.armed:
            return
        if event == "open":
            path, mode, flags = args
            if not (isinstance(flags, int) and flags & (os.O_WRONLY | os.O_RDWR)):
                return
        elif event not in _FILE_EVENTS:
            return
        path = os.fspath(args[0]) if isinstance(args[0], (str, os.PathLike)) else ""
        if str(path).startswith(self.folder):
            self._hit(
                f"{event} {str(path)[len(self.folder):]}",
                lambda: OSError(errno.ENOSPC, os.strerror(errno.ENOSPC), str(path)),
            )

    def watch_sql(self) -> None:
        from sqlalchemy import event
        from sqlalchemy.engine import Engine

        def before(conn, cursor, statement, parameters, context, executemany):  # noqa: ANN001
            if self.armed and statement.lstrip()[:6].upper() in {"INSERT", "UPDATE", "DELETE", "CREATE", "ALTER "}:
                self._hit("sql " + " ".join(statement.split())[:60], lambda: sqlite3.OperationalError("database or disk is full"))

        def commit(conn):  # noqa: ANN001
            if self.armed:
                self._hit("commit", lambda: sqlite3.OperationalError("database or disk is full"))

        event.listen(Engine, "before_cursor_execute", before)
        event.listen(Engine, "commit", commit)


def open_app(folder: Path):  # noqa: ANN201
    from fastapi.testclient import TestClient

    from tessellate.api.app import create_app
    from tessellate.core import deps
    from tests.fakes import FakeEmbeddingService, FakeOllama

    deps.init_app_state(data_dir=folder)
    deps.override_ai(ollama=FakeOllama(running=False), embeddings=FakeEmbeddingService(available=False))
    client = TestClient(create_app())
    return client


def unlock(client, password: str = PASSWORD) -> int:  # noqa: ANN001
    reply = client.post("/auth/unlock", json={"password": password})
    if reply.status_code == 200:
        client.headers["X-Auth-Token"] = reply.json()["token"]
    return reply.status_code


def seed(folder: Path) -> None:
    client = open_app(folder)
    client.headers["X-Auth-Token"] = client.post("/auth/setup", json={"password": PASSWORD}).json()["token"]
    ids = [client.post("/entries", json={"content": words}).json()["id"] for words in WORDS]
    for n in (0, 1):
        client.post(f"/entries/{ids[n]}/files", files={"file": (f"f{n}.txt", f"file {n} ".encode() * 900, "text/plain")})
    client.post("/documents", json={"title": "Paper", "content": "soakdoc the paper's words"})
    private = client.post("/entries", json={"content": SECRET}).json()["id"]
    assert client.post(f"/entries/{private}/privacy", json={"private": True}).status_code == 200
    client.delete(f"/entries/{ids[5]}")
    _made(client.post("/tags/bulk", json={"ids": ids[:3], "add": ["soaktag"], "remove": []}))
    board = _made(client.post("/whiteboard/boards", json={"name": "soakboard"}))["id"]
    for n in range(3):
        _made(client.post("/whiteboard/objects", json={"board_id": board, "kind": "text", "data": {"content": f"soaksticky{n}"}}))
    _made(client.post("/whiteboard/nodes", json={"board_id": board, "entry_id": ids[0], "x": 1, "y": 2}))
    _made(client.post("/reminders", json={"text": "soakremind", "due_at": "2030-01-01T09:00:00"}))
    _made(client.post("/conversations", json=_turn(1)))


def _made(reply) -> dict:  # noqa: ANN001
    assert reply.status_code < 300, (str(reply.request.url), reply.status_code, reply.text[:300])
    return reply.json()


def _turn(n: int) -> dict:
    return {"question": f"soakquestion{n}", "answer": f"soakanswer{n}"}


def close_app() -> None:
    from tessellate.core import deps, jobs

    jobs.shutdown(0.5)
    deps.get_db().engine.dispose()


# --- the operations -----------------------------------------------------------------


def op_save(client, box: Path) -> None:  # noqa: ANN001
    client.post("/entries", json={"content": "soaknew one more line"})


def op_edit(client, box: Path) -> None:  # noqa: ANN001
    row = client.get("/entries?limit=100").json()[-1]
    client.put(f"/entries/{row['id']}", json={"content": row["content"] + " soaknew edited"})


def op_attach(client, box: Path) -> None:  # noqa: ANN001
    row = client.get("/entries?limit=100").json()[-1]
    client.post(f"/entries/{row['id']}/files", files={"file": ("new.txt", b"soaknew file " * 500, "text/plain")})


def op_import(client, box: Path) -> None:  # noqa: ANN001
    files = [("files", (f"n{i}.md", f"soaknew imported {i}".encode(), "text/markdown")) for i in range(5)]
    client.post("/import/markdown", files=files)


def op_backup(client, box: Path) -> None:  # noqa: ANN001
    client.post("/backups")


def op_restore(client, box: Path) -> None:  # noqa: ANN001
    name = client.get("/backups").json()[-1]["name"]
    client.post("/backups/restore", json={"name": name})


def op_restore_zip(client, box: Path) -> None:  # noqa: ANN001
    client.post("/backups/bundle/restore", files={"file": ("b.zip", (box / "bundle.zip").read_bytes())})


def op_private(client, box: Path) -> None:  # noqa: ANN001
    row = next(e for e in client.get("/entries?limit=100").json() if e["content"].startswith("soakword00"))
    client.post(f"/entries/{row['id']}/privacy", json={"private": True})


def op_password(client, box: Path) -> None:  # noqa: ANN001
    client.post("/auth/change-password", json={"current_password": PASSWORD, "new_password": PASSWORD + "new"})


def op_settings(client, box: Path) -> None:  # noqa: ANN001
    client.put("/preferences", json={"backup_retention_count": 7})


def op_lock(client, box: Path) -> None:  # noqa: ANN001
    client.post("/auth/lock")


def _board(client) -> dict:  # noqa: ANN001
    """The seeded board as the page reads it."""
    board = next(b["id"] for b in client.get("/whiteboard/boards").json() if b["title"] == "soakboard")
    return {"board_id": board, **client.get("/whiteboard/", params={"board_id": board}).json()}


def _ids(client, *words: str) -> list[int]:  # noqa: ANN001
    return [e["id"] for e in client.get("/entries?limit=100").json() if e["content"].startswith(words)]


def op_doc(client, box: Path) -> None:  # noqa: ANN001
    """The document's autosave."""
    row = client.get("/documents").json()[0]
    _made(client.put(f"/documents/{row['id']}", json={"title": "Paper", "content": "soakdoc the paper's words, soaknew and more"}))


def op_doc_delete(client, box: Path) -> None:  # noqa: ANN001
    _made(client.delete(f"/documents/{client.get('/documents').json()[0]['id']}"))


def op_board_add(client, box: Path) -> None:  # noqa: ANN001
    data = {"content": "soaknew sticky"}
    _made(client.post("/whiteboard/objects", json={"board_id": _board(client)["board_id"], "kind": "text", "data": data}))


def op_board_move(client, box: Path) -> None:  # noqa: ANN001
    """One gesture over every object of the board."""
    moved = [{**o, "x": o["x"] + 50, "data": {**o["data"], "content": "soakmoved"}} for o in _board(client)["objects"]]
    _made(client.put("/whiteboard/items/save-many", json={"objects": moved}))


def op_board_delete(client, box: Path) -> None:  # noqa: ANN001
    board = _board(client)
    chosen = {kind: [row["id"] for row in board[kind]] for kind in ("nodes", "objects")}
    _made(client.post("/whiteboard/items/delete-many", json={"board_id": board["board_id"], **chosen}))


def op_delete(client, box: Path) -> None:  # noqa: ANN001
    _made(client.delete(f"/entries/{_ids(client, WORDS[0])[0]}"))


def op_empty_bin(client, box: Path) -> None:  # noqa: ANN001
    _made(client.post("/recycle-bin/empty"))


def op_merge(client, box: Path) -> None:  # noqa: ANN001
    _made(client.post("/duplicates/merge", json={"ids": _ids(client, WORDS[1], WORDS[2]), "use_ai": False}))


def op_tag(client, box: Path) -> None:  # noqa: ANN001
    _made(client.post("/tags/rename", json={"old": "soaktag", "new": "soaknewtag"}))


def op_space(client, box: Path) -> None:  # noqa: ANN001
    """A new space, then two notes moved to it: two asks, so either may be there without the other."""
    space = client.post("/spaces", json={"name": "Soakspace"}).json()
    _made(client.post(f"/spaces/{space['id']}/move-notes", json={"ids": _ids(client, WORDS[0], WORDS[1])}))


def op_chat(client, box: Path) -> None:  # noqa: ANN001
    chat = client.get("/conversations").json()[0]["id"]
    _made(client.post(f"/conversations/{chat}/turns", json=_turn(2)))


def op_erase(client, box: Path) -> None:  # noqa: ANN001
    _made(client.post("/notebook/erase", json={"password": PASSWORD, "word": "DELETE"}))


def op_open(client, box: Path) -> None:  # noqa: ANN001
    """The start itself, on a database that lacks a column and a version (`prepare`)."""


SCENARIOS = {
    "save": op_save, "edit": op_edit, "attach": op_attach, "import": op_import, "backup": op_backup,
    "restore": op_restore, "restore_zip": op_restore_zip, "private": op_private, "password": op_password,
    "settings": op_settings, "lock": op_lock, "migrate": op_open,
    "doc": op_doc, "doc_delete": op_doc_delete, "board_add": op_board_add, "board_move": op_board_move,
    "board_delete": op_board_delete, "delete": op_delete, "empty_bin": op_empty_bin, "merge": op_merge,
    "tag": op_tag, "space": op_space, "chat": op_chat, "erase": op_erase,
}


#: Asks that are several writes a person can go on from: some of the notes in, or the space made and the notes not yet moved.
SEVERAL = {"import", "space"}
#: Asks that leave the words as they were; every other one must have changed something, or nothing was tested.
SAME_WORDS = {"backup", "password", "settings", "lock", "migrate"}


def prepare(name: str, folder: Path, box: Path) -> None:
    """What the scenario needs in the notebook before the step that is killed."""
    if name in ("restore", "restore_zip"):
        client = open_app(folder)
        unlock(client)
        if name == "restore":
            assert client.post("/backups").status_code == 201
        else:
            reply = client.get("/export/backup")
            (box / "bundle.zip").write_bytes(reply.content)
        for row in client.get("/entries?limit=100").json():
            client.delete(f"/entries/{row['id']}")
        client.post("/entries", json={"content": "soaklive written since the backup"})
        close_app()
        for path in (folder / "uploads").iterdir() if name == "restore_zip" else ():
            path.write_bytes(b"live copy, not the backup's")
    if name == "migrate" and not (box / "old").exists():
        with closing(sqlite3.connect(folder / "tessellate.db")) as db:
            db.execute("DROP INDEX IF EXISTS ix_entries_archived")
            db.execute("ALTER TABLE documents DROP COLUMN archived") if "archived" in {
                r[1] for r in db.execute("PRAGMA table_info(documents)")} else None
            db.execute("PRAGMA user_version = 0")
            row = db.execute("SELECT version_num FROM alembic_version").fetchone() if db.execute(
                "SELECT 1 FROM sqlite_master WHERE name='alembic_version'").fetchone() else None
            db.commit()
            (box / "revision").write_text(row[0] if row else "")


# --- what is left -------------------------------------------------------------------

#: What else a person wrote or arranged, by table: the columns that say it.
KEPT = {
    "whiteboard_objects": "kind, data, x, y", "whiteboard_nodes": "x, y", "reminders": "text, due_at, deleted_at IS NOT NULL",
    "conversations": "title, messages", "categories": "name", "spaces": "name", "documents": "title, deleted_at IS NOT NULL",
}


def _kept(db, text: str) -> list:  # noqa: ANN001
    """Every row of one table of `KEPT`, or nothing on a notebook that has no such column yet."""
    try:
        return sorted(re.sub(r'"at": "[^"]*"', "", repr(row)) for row in db.execute(text))
    except sqlite3.OperationalError:
        return ["unreadable"]


def look(folder: Path) -> dict:
    """The state a person would find: words, bin, files, and whether the file is whole."""
    from tessellate.core import filecheck

    notebook = folder / "tessellate.db"
    with closing(sqlite3.connect(notebook if notebook.is_file() else folder / "memorymap.db")) as db:
        damage, _index = filecheck.check(db, full=True)
        cols = {r[1] for r in db.execute("PRAGMA table_info(entries)")}
        bin_col = "deleted_at" if "deleted_at" in cols else "is_deleted"
        #: A sealed text is different bytes every time: that it is sealed is what counts.
        notes = sorted(
            ("sealed" if private and "soak" not in words else words, binned, private)
            for words, binned, private in db.execute(f"SELECT content, {bin_col} IS NOT NULL, is_private FROM entries")
        )
        docs = sorted(r[0] for r in db.execute("SELECT content FROM documents"))
        files, known = [], set()
        #: Under its own name: the stored one is random, so differs in every run.
        for stored, named in db.execute("SELECT stored_name, filename FROM attachments ORDER BY id"):
            path = folder / "uploads" / stored
            known.add(stored)
            whole = hashlib.sha256(path.read_bytes()).hexdigest()[:12] if path.is_file() else "missing"
            files.append(["sealed", "sealed" if b"file" not in path.read_bytes() else "PLAIN"] if ".txt" not in named else [named, whole])
        more = {table: _kept(db, f"SELECT {cols} FROM {table}") for table, cols in KEPT.items()}
        #: The next note saved makes this one again.
        more["categories"] = [name for name in more["categories"] if name != "('Uncategorised',)"]
        more["placed"] = _kept(db, "SELECT e.content, e.tags, e.workspace_id FROM entries e WHERE NOT e.is_private AND e.content != 'written after'")
    stray = sorted(p.name for p in (folder / "uploads").glob("*") if p.is_file() and p.name not in known)
    left = sorted(p.name for p in folder.iterdir() if "tmp" in p.name or "partial" in p.name or p.name.startswith(".restore"))
    backups = sorted(p.name for p in (folder / "backups").glob("*") if p.is_file() and p.stat().st_size == 0) if (folder / "backups").is_dir() else []
    return {"check": "; ".join(damage) or "ok", "notes": [list(n) for n in notes], "docs": docs, "files": files, "more": more, "stray": stray, "left": left, "empty_backups": backups}


def _child(work) -> tuple[int, dict]:  # noqa: ANN001
    """Run `work` in a fork; its exit (negative for a signal) and what it wrote."""
    out = tempfile.TemporaryFile("w+")
    pid = os.fork()
    if pid == 0:
        code = 3
        try:
            json.dump(work(), out)
            out.flush()
            code = 0
        except Exception as exc:  # noqa: BLE001  # the parent reads it
            out.seek(0)
            json.dump({"error": f"{type(exc).__name__}: {exc}"[:300]}, out)
            out.flush()
        finally:  # whatever it was, the child never runs the parent's code
            os._exit(code)
    _, status = os.waitpid(pid, 0)
    out.seek(0)
    text = out.read()
    out.close()
    code = -os.WTERMSIG(status) if os.WIFSIGNALED(status) else os.WEXITSTATUS(status)
    return code, json.loads(text) if text else {}


def run_step(name: str, folder: Path, box: Path, at: int, mode: str) -> tuple[int, dict]:
    def work() -> dict:
        wire = Tripwire(folder, at, mode)
        wire.watch_sql()
        if name == "migrate":
            wire.armed = True
        client = open_app(folder)
        client.__class__.raise_server_exceptions = False
        client._transport.raise_server_exceptions = False
        if name != "migrate":
            unlock(client)
            wire.armed = True
        SCENARIOS[name](client, box)
        wire.armed = False
        close_app()
        return {"count": wire.count, "log": wire.log}

    return _child(work)


def _found(client, words: str) -> set[int]:  # noqa: ANN001
    """The notes a search for this note's own words answers with."""
    hits = client.get("/search", params={"q": words}).json()["hits"]
    return {hit["id"] for hit in hits if hit["kind"] == "note"}


def reopen(folder: Path) -> tuple[int, dict]:
    """The next start: opens, unlocks with either password, reads the private note."""

    def work() -> dict:
        client = open_app(folder)
        code = unlock(client)
        if code != 200:
            code = unlock(client, PASSWORD + "new")
        rows = client.get("/entries?limit=200").json()
        hidden = [e["content"] for e in rows if not e["is_private"] and e["id"] not in _found(client, e["content"])]
        saved = client.post("/entries", json={"content": "written after"}).status_code
        secret = any(SECRET in e["content"] for e in rows)
        close_app()
        return {"unlock": code, "secret": secret, "hidden": hidden, "saved": saved}

    return _child(work)


def verdict(name: str, mode: str, before: dict, after: dict, now: dict, opened: tuple[int, dict]) -> str:
    """Empty when nothing was lost, else what was."""
    if now["check"] != "ok":
        return f"damaged: {now['check']}"
    if opened[0] != 0 or opened[1].get("unlock") != 200 or opened[1].get("saved") != 201:
        return f"does not open: {opened}"
    if opened[1].get("hidden"):
        return f"search does not find: {opened[1]['hidden'][:2]}"
    if opened[1].get("secret") is False and any(n[0] == "sealed" and not n[1] for n in now["notes"]):
        return "the private note does not open"
    for table, rows in now["more"].items():
        was, then = before["more"][table], after["more"][table]
        if name in SEVERAL and set(was) & set(then) <= set(rows) <= set(was) | set(then):
            continue  # saved a piece at a time: each row is as it was or as it will be
        if rows not in (was, then):
            return f"{table}: neither before nor after"
    for field in ("notes", "docs", "files"):
        if now[field] in (before[field], after[field]):
            continue
        missing = [x for x in before[field] if x not in now[field]]
        if name == "import" and not missing:
            continue
        return f"{field}: neither before nor after ({len(missing)} of before missing)"
    whole = [state for state in (before, after) if all(now[f] == state[f] for f in ("notes", "docs", "files", "more"))]
    if name not in SEVERAL and not whole:
        parts = {**now["more"], **{f: now[f] for f in ("notes", "docs", "files")}}
        old = [p for p, held in parts.items() if held != {**after["more"], **after}.get(p)]
        return f"a mix of before and after: {', '.join(old)} as before, the rest not"
    if len(now["stray"]) > len(before["stray"]) and mode == "fail":
        return "a refused upload was left on the disk"
    if now["empty_backups"]:
        return f"an empty backup: {now['empty_backups']}"
    return ""


def _one(name, start, lane: Path, box: Path, at: int, mode: str, before: dict, after: dict, log: list) -> tuple:  # noqa: ANN001
    """One step on its own copy: where it was, what was lost, what was left lying about."""
    folder = lane / "run"
    shutil.copytree(start, folder)
    code, said = run_step(name, folder, box, at, mode)
    opened = reopen(folder)
    now = look(folder)
    now["notes"] = [n for n in now["notes"] if n[0] != "written after"]
    wrong = verdict(name, mode, before, after, now, opened)
    if mode == "kill" and code != -signal.SIGKILL and not said.get("count", at) < at:
        wrong = wrong or f"was not killed (exit {code} {said.get('error', '')})"
    left = now["left"] + (["stray upload"] if len(now["stray"]) > len(before["stray"]) else [])
    shutil.rmtree(lane)
    return log[at - 1], wrong, left


def _lanes(work) -> list:  # noqa: ANN001
    """`work(n)` in LANES forks at once; what each returned."""
    pids = []
    for n in range(LANES):
        out = tempfile.TemporaryFile("w+")
        pid = os.fork()
        if pid == 0:
            code = 3
            try:
                json.dump(work(n), out)
                out.flush()
                code = 0
            except Exception:  # noqa: BLE001  # said, then the parent sees no answer
                traceback.print_exc()
            finally:
                os._exit(code)
        pids.append((pid, out))
    answers = []
    for pid, out in pids:
        os.waitpid(pid, 0)
        out.seek(0)
        answers.append(json.loads(out.read()))
        out.close()
    return answers


def run(name: str, base: Path, mode: str = "kill", every: int = 1, say=print, old: bool = False) -> list[tuple[int, str, str]]:  # noqa: ANN001
    """Every step of one scenario: the ones that lost something, as (step, where, what)."""
    box = Path(tempfile.mkdtemp(prefix=f"kill-{name}-"))
    try:
        if old:
            (box / "old").touch()
        start = box / "start"
        shutil.copytree(base, start)
        code, said = _child(lambda: prepare(name, start, box) or {})
        assert code == 0, (name, said)
        before = look(start)
        dry = box / "dry"
        shutil.copytree(start, dry)
        code, said = run_step(name, dry, box, 0, mode)
        assert code == 0, (name, said)
        after = look(dry)
        assert name in SAME_WORDS or after != before, f"{name} did nothing"
        steps, log, bad, strays = said["count"], said["log"], [], set()
        def lane(n: int) -> list:
            rows = []
            for at in list(range(1, steps + 1, every))[n::LANES]:
                rows.append([at, *_one(name, start, box / f"lane{n}", box, at, mode, before, after, log)])
            return rows

        for rows in _lanes(lane):
            for at, where, wrong, left in rows:
                strays |= set(left)
                if wrong:
                    bad.append((at, where, wrong))
        bad.sort()
        say(f"{name:12} {mode} steps {steps:3} lost {len(bad):3}  left behind: {sorted(strays) or 'nothing'}")
        for at, where, wrong in bad[:12]:
            say(f"    step {at} at [{where}]: {wrong}")
        return bad
    finally:
        shutil.rmtree(box, ignore_errors=True)


def load() -> None:
    """Import everything once, so each fork starts from a warm process, and
    leave out the work an unlock starts in the background: its writes land at a
    different step on every run."""
    from tessellate.ai import wiring
    from tessellate.api.app import create_app
    from tessellate.core import afterunlock, deps

    wiring.register()
    afterunlock.arm = lambda held=True: afterunlock.disarm()
    #: Nor the launch's warm-ups: they write nothing, and a fork taken while one's thread held the start-up lock
    #: (`afterunlock.turn`) waited for it for ever.
    afterunlock.defer = lambda name, run, *, gentle=False: None
    #: A start-up thread of this process may hold the turn as it forks, and no thread of the fork would ever let go.
    os.register_at_fork(after_in_child=lambda: setattr(afterunlock, "_turn", threading.RLock()))
    #: On a throwaway folder: with none given the app would open the repository's own `data/`.
    #: The setting too, for a late thread that asks once the state is reset.
    with tempfile.TemporaryDirectory(prefix="kill-load-") as nowhere:
        os.environ["TESSELLATE_DATA_DIR"] = nowhere
        deps.init_app_state(data_dir=nowhere)
        create_app(lazy_routes=False)
        deps.reset_app_state()


def main(argv: list[str]) -> int:
    values = {argv[i + 1] for i, a in enumerate(argv[:-1]) if a in ("--every", "--from")}
    unknown = [a for a in argv if a not in SCENARIOS and a not in values and a not in ("--fail", "--every", "--from")]
    if unknown:  # `--help` too: with no name it would run every scenario
        print(f"not known: {' '.join(unknown)}\n{__doc__}\nscenarios: {' '.join(SCENARIOS)}")
        return 2
    mode = "fail" if "--fail" in argv else "kill"
    every = int(argv[argv.index("--every") + 1]) if "--every" in argv else 1
    names = [a for a in argv if a in SCENARIOS] or list(SCENARIOS)
    started = time.monotonic()
    load()
    if "--from" in argv:  # a notebook an older version wrote, moved forward
        lost = len(run("migrate", Path(argv[argv.index("--from") + 1]), mode, every, old=True))
        print(f"{lost} steps lost something, {time.monotonic() - started:.0f} s")
        return 1 if lost else 0
    box = Path(tempfile.mkdtemp(prefix="kill-base-"))
    try:
        base = box / "base"
        code, said = _child(lambda: seed(base) or close_app() or {})
        assert code == 0, said
        lost = sum(len(run(name, base, mode, every)) for name in names)
    finally:
        shutil.rmtree(box, ignore_errors=True)
    print(f"{lost} steps lost something, {time.monotonic() - started:.0f} s")
    return 1 if lost else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
