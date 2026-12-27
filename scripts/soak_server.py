"""The server half of scripts/soak.js: the app on a stepped clock, a notebook to start from, and the full check.

    python scripts/soak_server.py seed DIR N          a notebook of N notes, with its password
    python scripts/soak_server.py serve DIR PORT      the app; its clock runs from the seconds in DIR/../clock
    python scripts/soak_server.py check DIR LEDGER    every word in LEDGER against the store; problems as JSON
    python scripts/soak_server.py restore DIR ZIP     a full backup put into an empty folder: every row and file compared

The clock is the tests' own (`tests/_clock.py`), so a day is a number in a file and not a day. The check opens the
notebook read-only and asks nothing of the app: what is on the disk is what the owner has.
"""

from __future__ import annotations

import hashlib
import json
import os
import random
import sqlite3
import sys
from contextlib import closing
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT)]

PASSWORD = "testpassword123"  # the sweeps' own (scratchpad/ui-sweeps/lib.js)
#: A Monday morning; the page adds the same seconds to its own clock.
START = datetime(2026, 6, 1, 8, 30, tzinfo=timezone.utc)
CATEGORIES = ("Work", "Clients", "Home", "Reading", "Ideas")
WORDS = (
    "meeting budget draft review client garden recipe invoice lecture chapter report design travel train supplier "
    "contract estimate survey photo kitchen paint window harvest library museum concert budget schedule"
).split()
#: The rows each kind of thing is kept in: table, the columns its words may be in, and the bin column.
STORE = {
    "note": ("entries", ("content",), "deleted_at"),
    "document": ("documents", ("title", "content"), "deleted_at"),
    "reminder": ("reminders", ("text",), "deleted_at"),
    "contact": ("contacts", ("name", "description"), None),
    "object": ("whiteboard_objects", ("data",), None),
    "turn": ("conversations", ("messages",), None),
}


def _digest(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()[:16]


def _pin(folder: Path) -> None:
    """The app's clocks answer START plus the seconds in the clock file plus the time since it was written."""
    import pytest

    from tests._clock import pin_clock

    path = folder.parent / "clock"

    def now() -> datetime:
        since = datetime.now(timezone.utc).timestamp() - path.stat().st_mtime
        return START + timedelta(seconds=float(path.read_text() or 0) + since)

    pin_clock(pytest.MonkeyPatch(), now)


def seed(folder: Path, count: int) -> None:
    """N notes written over the two years before, a tenth of them linked by title, one in fifty in the bin."""
    from fastapi.testclient import TestClient

    from tessellate.api.app import create_app
    from tessellate.core import deps
    from tessellate.core.database import Category, Entry, EntryLink

    folder.mkdir(parents=True, exist_ok=True)
    client = TestClient(create_app())
    _pin(folder)
    reply = client.post("/auth/setup", json={"password": PASSWORD})
    if reply.status_code != 200:
        raise SystemExit(f"no password was set: {reply.text}")
    rng = random.Random(7)
    with deps.get_db().session() as session:
        shelves = [Category(name=name) for name in CATEGORIES]
        session.add_all(shelves)
        session.flush()
        notes = []
        for n in range(count):
            at = (START - timedelta(days=rng.uniform(1, 730))).replace(tzinfo=None)
            words = " ".join(rng.choices(WORDS, k=rng.randint(8, 60)))
            notes.append(Entry(content=f"Seeded {n}\n\n{words}.", category_id=rng.choice(shelves).id, created_at=at, updated_at=at,
                               deleted_at=(START - timedelta(days=3)).replace(tzinfo=None) if n % 50 == 49 else None))
        session.add_all(notes)
        session.flush()
        live = [note.id for note in notes if note.deleted_at is None]
        session.add_all(EntryLink(source_entry_id=a, target_entry_id=b) for a, b in
                        {tuple(rng.sample(live, 2)) for _ in range(count // 10)})
        session.commit()
        kept = {str(note.id): [_digest(note.content), note.deleted_at is not None] for note in notes}
    (folder.parent / "seeded.json").write_text(json.dumps(kept))
    deps.get_db().engine.dispose()


def serve(folder: Path, port: int) -> None:
    import uvicorn

    from tessellate.api.app import create_app

    app = create_app()
    _pin(folder)
    uvicorn.run(app, port=port, log_level="warning")


def check(folder: Path, ledger: Path) -> dict:
    from tessellate.core import filecheck

    asked = json.loads(ledger.read_text())
    seeded = json.loads((folder.parent / "seeded.json").read_text())
    wrong: list[str] = []
    with closing(sqlite3.connect(f"file:{folder / 'tessellate.db'}?mode=ro", uri=True)) as db:
        damage, index = filecheck.check(db, full=True)
        wrong += [f"the file: {line}" for line in damage]
        if index:  # SQLite 3.44 to 3.46.0 calls a good index bad until it is merged (core/filecheck.py): merge a copy
            with closing(sqlite3.connect(":memory:")) as copy:
                db.backup(copy)
                filecheck.optimize_fts(copy)
                wrong += [f"the search index: {line}" for line in filecheck.check(copy, full=True)[1]]
        loose = db.execute("PRAGMA foreign_key_check").fetchall()
        wrong += [f"{len(loose)} rows point at nothing, first {loose[0]}"] if loose else []
        for item in asked:
            table, columns, binned = STORE[item["kind"]]
            row = db.execute(f"SELECT {', '.join(columns)}, {binned or 'NULL'} FROM {table} WHERE id = ?", (item["id"],)).fetchone()  # noqa: S608
            name = f"{item['kind']} {item['id']} ({item.get('from', '')})"
            if row is None:
                wrong += [f"{name} is gone"] if item["where"] != "gone" else []
                continue
            text = "\n".join(str(part or "") for part in row[:-1])
            wrong += [f"{name} has lost {word!r}" for word in item["words"] if word not in text]
            if binned and (row[-1] is not None) != (item["where"] == "bin"):
                wrong.append(f"{name} should be {item['where']} and is {'in the bin' if row[-1] else 'live'}")
        touched = {str(item["id"]) for item in asked if item["kind"] == "note"}
        now = {str(i): [_digest(content), gone is not None] for i, content, gone in db.execute("SELECT id, content, deleted_at FROM entries")}
        wrong += [f"seeded note {i} is {'changed' if i in now else 'gone'}" for i, was in seeded.items() if i not in touched and now.get(i) != was]
        known = set()
        for stored, size in db.execute("SELECT stored_name, size FROM attachments"):
            known.add(stored)
            path = folder / "uploads" / stored
            if not path.is_file() or path.stat().st_size != size:
                wrong.append(f"the file {stored} is {'short' if path.is_file() else 'missing'}")
        known |= {row[0] for row in db.execute("SELECT filename FROM media_uploads")}
        wrong += [f"a file with no row: {p.name}" for p in (folder / "uploads").glob("*") if p.is_file() and p.name not in known]
        rows = {name: db.execute(f"SELECT count(*) FROM {name}").fetchone()[0] for name in  # noqa: S608
                ("entries", "audit_log", "entry_revisions", "document_revisions", "search_docs", "job_runs")}
        pages = db.execute("SELECT (SELECT * FROM pragma_page_count) * (SELECT * FROM pragma_page_size)").fetchone()[0]
    return {"wrong": wrong, "asked": len(asked), "seeded": len(seeded), "bytes": pages, "rows": rows}


def _whole(folder: Path) -> dict:
    """Every row of every table by its primary key, and every file by its bytes."""
    out: dict = {}
    with closing(sqlite3.connect(f"file:{folder / 'tessellate.db'}?mode=ro", uri=True)) as db:
        names = [r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type = 'table' AND sql NOT LIKE '%VIRTUAL%'")]
        for name in names:
            if not name.startswith("sqlite_") and "_fts" not in name:  # the index is checked by its own command
                out[name] = sorted(repr(row) for row in db.execute(f"SELECT * FROM {name}"))  # noqa: S608
    out["uploads"] = sorted(f"{p.name} {hashlib.sha256(p.read_bytes()).hexdigest()}" for p in (folder / "uploads").glob("*") if p.is_file())
    return out


def restore(folder: Path, bundle: Path) -> dict:
    """The backup in a new, empty folder, through the app's own restore; then the two compared."""
    from fastapi.testclient import TestClient

    from tessellate.api.app import create_app
    from tessellate.core import deps

    empty = folder.parent / "restored"
    os.environ["TESSELLATE_DATA_DIR"] = str(empty)
    app = create_app()
    _pin(folder)  # before the start: its threads import modules, and one half imported has no clock to pin yet
    with TestClient(app) as client:
        token = client.post("/auth/setup", json={"password": PASSWORD}).json()["token"]
        client.headers["X-Auth-Token"] = token
        reply = client.post("/backups/bundle/restore", files={"file": ("b.zip", bundle.read_bytes())})
    if reply.status_code != 200:
        return {"wrong": [f"the restore answered {reply.status_code}: {reply.text[:300]}"], "rows": 0, "files": 0}
    deps.get_db().engine.dispose()
    before, after = _whole(folder), _whole(empty)
    wrong = []
    #: What the restore and the server write of their own accord: the log of it, the jobs run, who is signed in, and
    #: how the index is packed on the disk. The words it holds (`search_docs`) are compared.
    packed = {f"search_index_{part}" for part in ("data", "idx", "docsize", "content", "config")}
    for name in sorted(set(before) - {"audit_log", "job_run_log", "job_runs", "jobs", "users"} - packed):
        lost, more = set(before[name]) - set(after.get(name, [])), set(after.get(name, [])) - set(before[name])
        if lost or more:
            wrong.append(f"{name}: {len(lost)} not restored, {len(more)} not in the notebook, first {str(sorted(lost or more)[0])[:200]}")
    return {"wrong": wrong, "rows": sum(map(len, before.values())) - len(before["uploads"]), "files": len(before["uploads"])}


def main(argv: list[str]) -> int:
    if len(argv) != 3 or argv[0] not in {"seed", "serve", "check", "restore"}:
        print(__doc__)
        return 2
    folder = Path(argv[1]).resolve()
    os.environ["TESSELLATE_DATA_DIR"] = str(folder)
    if argv[0] == "seed":
        seed(folder, int(argv[2]))
    elif argv[0] == "serve":
        serve(folder, int(argv[2]))
    else:
        print(json.dumps((check if argv[0] == "check" else restore)(folder, Path(argv[2]).resolve())))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
