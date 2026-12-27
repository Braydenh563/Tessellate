"""The bad days a notebook has, played on a real server: a full disk, a folder
that turned read-only, a file another program holds, settings and caches cut in
half, a clock put back, a zone changed (w-soak-1222).

    PYTHONPATH=src:. .venv/bin/python scripts/bad_days.py [scenario ...]

Each scenario gets its own folder and its own server process, never the
person's. One line each: what the app said while it was wrong, and whether every
word was there after. The full-disk and read-only ones need root (a small tmpfs)
and say so when they are skipped. Exit code 1 when a word was lost, a request
answered with a bare error, or the app did not come back by itself.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import signal
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
import uuid
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing, contextmanager
from pathlib import Path

import small_disk  # beside this file, the folder a script is run from is on the path

ROOT = Path(__file__).resolve().parents[1]
PASSWORD = "bad-days-password"
BARE = "Something went wrong inside"


def _hash(text: str) -> str:
    """What a window sends with a save: the fingerprint of the words it opened (core/content_hash.py)."""
    return hashlib.sha256(text.encode()).hexdigest()[:16]


class Server:
    """One server on one folder. `call` answers `(status, body)` and never raises on a status."""

    def __init__(self, folder: Path, root: Path = ROOT, stepped: bool = False, **env: str) -> None:
        """`stepped`: its clock is the number in the file `clock` beside the folder (scripts/soak_server.py)."""
        with closing(socket.socket()) as probe:
            probe.bind(("127.0.0.1", 0))
            self.port = probe.getsockname()[1]
        self.folder, self.token = folder, ""
        handle, log = tempfile.mkstemp(prefix="bad-days-", suffix=".log")
        os.close(handle)  # left open, it holds the file on Windows and `drop_log` cannot delete it
        self.log = Path(log)
        plain = ["-m", "uvicorn", "tessellate.api.app:create_app", "--factory", "--port", str(self.port)]
        self.out = self.log.open("w")
        self.process = subprocess.Popen(
            [sys.executable, *([str(ROOT / "scripts/soak_server.py"), "serve", str(folder), str(self.port)] if stepped else plain)],
            cwd=root, stdout=self.out, stderr=subprocess.STDOUT, start_new_session=True,
            env={**os.environ, "PYTHONPATH": str(root / "src"), "TESSELLATE_DATA_DIR": str(folder),
                 "TESSELLATE_NO_AUTO_INSTALL": "1", **env},
        )

    def up(self, wait: float = 40) -> bool:
        end = time.monotonic() + wait
        while time.monotonic() < end and self.process.poll() is None:
            try:
                if self.call("GET", "/health")[0] < 500:
                    return True
            except OSError:
                time.sleep(0.2)
        return False

    def call(self, method: str, path: str, body=None, timeout: float = 40):  # noqa: ANN001, ANN201
        data, headers = None, {"X-Auth-Token": self.token}
        if isinstance(body, bytes):
            edge = uuid.uuid4().hex
            data = (f'--{edge}\r\nContent-Disposition: form-data; name="file"; filename="soak.txt"\r\n'
                    "Content-Type: text/plain\r\n\r\n").encode() + body + f"\r\n--{edge}--\r\n".encode()
            headers["Content-Type"] = f"multipart/form-data; boundary={edge}"
        elif body is not None:
            data, headers["Content-Type"] = json.dumps(body).encode(), "application/json"
        request = urllib.request.Request(f"http://127.0.0.1:{self.port}{path}", data, headers, method=method)
        try:
            with urllib.request.urlopen(request, timeout=timeout) as reply:
                status, raw = reply.status, reply.read()
        except urllib.error.HTTPError as refused:
            status, raw = refused.code, refused.read()
        try:
            return status, json.loads(raw)
        except ValueError:
            return status, raw[:200].decode(errors="replace")

    def enter(self) -> int:
        """Unlock, or make the password on a new folder."""
        for path in ("/auth/unlock", "/auth/setup"):
            status, body = self.call("POST", path, {"password": PASSWORD})
            if status == 200:
                self.token = body["token"]
                return status
        return status

    def notes(self) -> dict[int, str]:
        return {e["id"]: e["content"] for e in self.call("GET", "/entries?limit=500")[1]}

    def stop(self, how: int = signal.SIGTERM) -> None:
        if self.process.poll() is None:
            if os.name == "nt":  # its children too: one left behind holds the log and the small disk open
                subprocess.run(["taskkill", "/F", "/T", "/PID", str(self.process.pid)], capture_output=True, check=False)
            else:
                self.process.send_signal(how)
            try:
                self.process.wait(20)
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.wait()
        self.out.close()

    def drop_log(self) -> None:
        """Windows lets go of an ended process's files a moment late: ask for a few seconds, then leave it in Temp."""
        for _ in range(50):
            try:
                self.log.unlink(missing_ok=True)
                return
            except PermissionError:
                time.sleep(0.2)
        print(f"left behind, still held: {self.log}", flush=True)


class Day:
    """What one scenario saw: `ok` until something is wrong, and the sentences the app said."""

    def __init__(self, name: str, box: Path) -> None:
        self.name, self.box, self.wrong, self.said = name, box, [], []

    @contextmanager
    def server(self, folder: Path, stepped: bool = False, **env: str):  # noqa: ANN201
        server = Server(folder, stepped=stepped, **env)
        try:
            if not server.up():
                self.unopened(server)
            elif server.enter() != 200:
                self.wrong.append("did not unlock")
            yield server
        finally:
            server.stop()
            server.drop_log()

    def unopened(self, server: Server) -> None:
        """It did not start: fine when its last word is a sentence for the person."""
        last = server.log.read_text().strip().splitlines()[-1:] or ["nothing"]
        if "Your notes are safe" in last[0]:
            self.said.append(last[0].split("Error: ")[-1])
        else:
            self.wrong.append("did not start: " + last[0][-300:])

    def heard(self, status: int, body, good: tuple[int, ...] = (200, 201)) -> bool:  # noqa: ANN001
        """True when the write was taken. A refusal has to be a sentence, not a bare error."""
        if status in good:
            return True
        detail = body.get("detail") if isinstance(body, dict) else str(body)
        text = f"{status} {detail}"
        if text not in self.said:
            self.said.append(text)
        if status == 500 or BARE in str(detail):
            self.wrong.append(f"a bare error: {text}")
        return False

    def same(self, server: Server, wanted: dict[int, str], when: str) -> None:
        held = server.notes()
        lost = [n for n, words in wanted.items() if held.get(n) != words]
        if lost:
            self.wrong.append(f"{when}: {len(lost)} notes lost or changed")


def _write_everything(day: Day, server: Server, wanted: dict[int, str], mark: str) -> int:
    """One of each everyday write; `wanted` follows what the app said it kept. Returns how many were kept."""
    kept = 0
    status, body = server.call("POST", "/entries", {"content": f"{mark} a new note " + "words " * 400})
    if day.heard(status, body):
        wanted[body["id"]] = body["content"]
        kept += 1
    first = min(wanted)
    changed = f"{mark} edited " + "again " * 400
    if day.heard(*server.call("PUT", f"/entries/{first}", {"content": changed})):
        wanted[first] = changed
        kept += 1
    kept += day.heard(*server.call("POST", f"/entries/{first}/files", f"{mark} file ".encode() * 4000))
    kept += day.heard(*server.call("POST", "/documents", {"title": mark, "content": "a page " * 900}))
    kept += day.heard(*server.call("PUT", "/preferences", {"user_name": mark}))
    kept += day.heard(*server.call("POST", "/backups"))
    return kept


def _seed(server: Server, count: int = 12) -> dict[int, str]:
    wanted = {}
    for n in range(count):
        body = server.call("POST", "/entries", {"content": f"line {n} written on a good day"})[1]
        wanted[body["id"]] = body["content"]
    return wanted


@contextmanager
def _small_disk(day: Day, megabytes: int):  # noqa: ANN202
    place = day.box / "disk"
    place.mkdir()
    if not small_disk.mount(place, megabytes):
        day.said.append("skipped: needs root or an administrator for a small disk")
        yield None
        return
    try:
        yield place
    finally:
        small_disk.umount(place)


def full_disk(day: Day) -> None:
    with _small_disk(day, 40) as place:
        if place is None:
            return
        with day.server(place / "n") as server:
            wanted = _seed(server)
            for left in (400_000, 120_000, 40_000, 8_000, 0):
                free = shutil.disk_usage(place).free
                with (place / f"fill{left}").open("wb") as fill:
                    fill.write(b"x" * max(free - left, 0))
                _write_everything(day, server, wanted, f"left{left}")
                day.same(server, wanted, f"with {left} bytes left")
            server.stop(signal.SIGKILL)
        with day.server(place / "n") as server:
            if server.token:
                day.same(server, wanted, "started on the full disk")
        for path in place.glob("fill*"):
            path.unlink()
        with day.server(place / "n") as server:
            day.same(server, wanted, "started with room again")
            if _write_everything(day, server, wanted, "room again") != 6:
                day.wrong.append("still refuses once there is room")
            day.same(server, wanted, "with room again")


def _takes_a_write(place: Path) -> bool:
    try:
        (place / "probe").write_bytes(b"x")
    except OSError:
        return False
    return True


def read_only(day: Day) -> None:
    with _small_disk(day, 60) as place:
        if place is None:
            return

        with day.server(place / "n") as server:
            wanted = _seed(server)
        # The folder is read-only from before the start: a file held open for writing stops a remount.
        if not small_disk.writable(place, False):
            day.said.append("skipped: the disk would not turn read-only")
            return
        if _takes_a_write(place):
            day.wrong.append("the disk said it is read-only and took a write: nothing was checked")
            return
        with day.server(place / "n") as server:
            if server.token:
                _write_everything(day, server, wanted, "read only")
                day.same(server, wanted, "read only")
        small_disk.writable(place, True)
        with day.server(place / "n") as server:
            _write_everything(day, server, wanted, "writable")
            day.same(server, wanted, "writable again")


def held_by_another(day: Day) -> None:
    """A backup or antivirus holds the file: longer than the app waits, then lets go."""
    folder = day.box / "n"
    with day.server(folder) as server:
        wanted = _seed(server)
        with closing(sqlite3.connect(folder / "tessellate.db", isolation_level=None)) as other:
            other.execute("BEGIN IMMEDIATE")
            day.heard(*server.call("POST", "/entries", {"content": "while it was held"}))
            day.heard(*server.call("PUT", f"/entries/{min(wanted)}", {"content": "while it was held"}))
            day.same(server, wanted, "while held")
            other.execute("ROLLBACK")
        _write_everything(day, server, wanted, "let go")
        day.same(server, wanted, "let go")
    with closing(sqlite3.connect(folder / "tessellate.db", isolation_level=None)) as other:
        other.execute("BEGIN IMMEDIATE")
        server = Server(folder)
        time.sleep(12)
        other.execute("ROLLBACK")
    try:
        if not server.up() or server.enter() != 200:
            day.wrong.append("held at the start: did not come up")
        else:
            day.same(server, wanted, "held at the start")
    finally:
        server.stop()


def torn_files(day: Day) -> None:
    """Every small file the app keeps beside the notebook, empty, cut in half and full of rubbish."""
    folder = day.box / "n"
    with day.server(folder) as server:
        wanted = _seed(server)
        _write_everything(day, server, wanted, "torn")
    small = [p.relative_to(folder) for p in folder.rglob("*")
             if p.is_file() and p.parts[len(folder.parts)] not in ("uploads", "backups") and not p.name.startswith("tessellate.db")
             and p.suffix != ".log"]
    day.said.append(f"{len(small)} files, in " + ", ".join(sorted({str(p if len(p.parts) == 1 else p.parent) for p in small})))
    for shape in ("empty", "half", "rubbish"):
        copy = day.box / shape
        shutil.copytree(folder, copy)
        for name in small:
            raw = (copy / name).read_bytes()
            (copy / name).write_bytes({"empty": b"", "half": raw[: len(raw) // 2], "rubbish": b"\x00\xff{not json" * 9}[shape])
        with day.server(copy) as server:
            held = dict(wanted)
            day.same(server, held, shape)
            for path in ("/settings", "/search?q=line", "/graph", "/tasks", "/reminders", "/backups", "/preferences"):
                status, body = server.call("GET", path)
                if status >= 500:
                    day.wrong.append(f"{shape}: {path} {status}")
            _write_everything(day, server, held, shape)
            day.same(server, held, f"{shape}, after new writes")


def two_copies(day: Day) -> None:
    """Two copies of the app on one folder, both writing at once, one of them killed in the middle of it."""
    folder = day.box / "n"
    with day.server(folder) as one, day.server(folder) as two:
        wanted = _seed(one)
        day.same(two, wanted, "the second copy")
        first, *rest = sorted(wanted)

        def writes(server: Server, mark: str, mine: list[int]) -> dict[int, str]:
            kept = {}
            for n in range(40):
                status, body = server.call("POST", "/entries", {"content": f"{mark} {n} while both were open"})
                if day.heard(status, body):
                    kept[body["id"]] = body["content"]
                words = f"{mark} edit {n}"
                if day.heard(*server.call("PUT", f"/entries/{mine[n % len(mine)]}", {"content": words})):
                    kept[mine[n % len(mine)]] = words
            return kept

        with ThreadPoolExecutor(2) as pool:
            for done in [pool.submit(writes, one, "one", rest[::2]), pool.submit(writes, two, "two", rest[1::2])]:
                wanted.update(done.result())
        day.same(one, wanted, "both writing, read by the first")
        day.same(two, wanted, "both writing, read by the second")
        # One note open in both and saved at the same moment: one save is taken, the other hears of it, never covers it.
        odd = 0
        for n in range(25):
            base = _hash(wanted[first])
            said = [f"{who} words {n}" for who in ("the first copy's", "the second copy's")]
            with ThreadPoolExecutor(2) as pool:
                saves = [pool.submit(s.call, "PUT", f"/entries/{first}", {"content": w, "base_hash": base}) for s, w in zip((one, two), said)]
            got = [save.result()[0] for save in saves]
            odd += sorted(got) != [200, 409]
            wanted[first] = one.notes()[first]
            if 200 in got and wanted[first] not in [w for w, status in zip(said, got) if status == 200]:
                day.wrong.append("one note saved in both at once: neither save is there")
        if odd:
            day.wrong.append(f"one note saved in both at once: {odd} of 25 rounds did not refuse the later one")
        with ThreadPoolExecutor(1) as pool:
            going = pool.submit(writes, one, "after", rest[:3])
            time.sleep(0.3)
            two.stop(signal.SIGKILL)
            wanted.update(going.result())
        day.same(one, wanted, "one copy killed")
    with day.server(folder) as server:
        day.same(server, wanted, "opened again")
    with closing(sqlite3.connect(folder / "tessellate.db")) as conn:
        if conn.execute("PRAGMA integrity_check").fetchone() != ("ok",):
            day.wrong.append("the notebook file is damaged")


def clock_and_zone(day: Day) -> None:
    """The computer's zone changes, then its clock runs eleven years ahead for one start and is put back."""
    folder, clock = day.box / "n", day.box / "clock"
    year = 366 * 86400

    def at(server: Server) -> tuple:
        due = [(r["id"], r["due_at"]) for r in server.call("GET", "/reminders")[1]]
        return due, sorted(e["id"] for e in server.call("GET", "/entries?deleted=true")[1])

    clock.write_text("0")
    with day.server(folder, stepped=True, TZ="Australia/Sydney") as server:
        wanted = _seed(server)
        gone = min(wanted)
        day.heard(*server.call("POST", "/reminders", {"text": "ring the bank", "due_at": "2026-06-03T09:00:00+10:00"}))
        day.heard(*server.call("DELETE", f"/entries/{gone}"), good=(200, 204))
        wanted.pop(gone)
        before = at(server)
    for when, seconds, zone in (("another zone", 3600, "America/Los_Angeles"), ("eleven years ahead", 11 * year, "Australia/Sydney"),
                                ("the clock put back", 7200, "Australia/Sydney"), ("a day before it was written", -86400, "Pacific/Kiritimati")):
        clock.write_text(str(seconds))
        with day.server(folder, stepped=True, TZ=zone) as server:
            day.same(server, wanted, when)
            if at(server) != before:
                day.wrong.append(f"{when}: the reminder or the bin changed: {before} is {at(server)}")
            status, body = server.call("POST", "/entries", {"content": f"written with {when}"})
            if day.heard(status, body):
                wanted[body["id"]] = body["content"]


SCENARIOS = {f.__name__: f for f in (full_disk, read_only, held_by_another, torn_files, two_copies, clock_and_zone)}


def main(argv: list[str]) -> int:
    names = [a for a in argv if not a.startswith("-")] or list(SCENARIOS)
    bad = 0
    for name in names:
        box = Path(tempfile.mkdtemp(prefix=f"bad-days-{name}-"))
        day, began = Day(name, box), time.monotonic()
        try:
            SCENARIOS[name](day)
        finally:
            shutil.rmtree(box, ignore_errors=True)
        bad += bool(day.wrong)
        print(f"{name:16} {'WRONG' if day.wrong else 'whole'}  {time.monotonic() - began:.0f} s", flush=True)
        for line in dict.fromkeys(day.wrong):
            print(f"    wrong: {line}")
        for line in day.said:
            print(f"    said:  {line}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
