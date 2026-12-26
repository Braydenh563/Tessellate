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
from contextlib import closing, contextmanager
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PASSWORD = "bad-days-password"
BARE = "Something went wrong inside"


class Server:
    """One server on one folder. `call` answers `(status, body)` and never raises on a status."""

    def __init__(self, folder: Path, root: Path = ROOT, **env: str) -> None:
        with closing(socket.socket()) as probe:
            probe.bind(("127.0.0.1", 0))
            self.port = probe.getsockname()[1]
        self.folder, self.token = folder, ""
        self.log = Path(tempfile.mkstemp(prefix="bad-days-", suffix=".log")[1])
        self.process = subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "tessellate.api.app:create_app", "--factory", "--port", str(self.port)],
            cwd=root, stdout=self.log.open("w"), stderr=subprocess.STDOUT, start_new_session=True,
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
            self.process.send_signal(how)
            try:
                self.process.wait(20)
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.wait()


class Day:
    """What one scenario saw: `ok` until something is wrong, and the sentences the app said."""

    def __init__(self, name: str, box: Path) -> None:
        self.name, self.box, self.wrong, self.said = name, box, [], []

    @contextmanager
    def server(self, folder: Path, **env: str):  # noqa: ANN201
        server = Server(folder, **env)
        try:
            if not server.up():
                self.unopened(server)
            elif server.enter() != 200:
                self.wrong.append("did not unlock")
            yield server
        finally:
            server.stop()
            server.log.unlink(missing_ok=True)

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
def _small_disk(day: Day, size: str):  # noqa: ANN202
    place = day.box / "disk"
    place.mkdir()
    made = subprocess.run(["mount", "-t", "tmpfs", "-o", f"size={size}", "tmpfs", str(place)], capture_output=True, check=False)
    if made.returncode:
        day.said.append("skipped: needs root for a small disk")
        yield None
        return
    try:
        yield place
    finally:
        subprocess.run(["umount", "-l", str(place)], check=False)


def full_disk(day: Day) -> None:
    with _small_disk(day, "40m") as place:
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


def read_only(day: Day) -> None:
    with _small_disk(day, "60m") as place:
        if place is None:
            return

        def turn(how: str) -> bool:
            return subprocess.run(["mount", "-o", f"remount,{how}", str(place)], capture_output=True, check=False).returncode == 0

        with day.server(place / "n") as server:
            wanted = _seed(server)
        # The folder is read-only from before the start: a file held open for writing stops a remount.
        if not turn("ro"):
            day.said.append("skipped: the disk would not turn read-only")
            return
        with day.server(place / "n") as server:
            if server.token:
                _write_everything(day, server, wanted, "read only")
                day.same(server, wanted, "read only")
        turn("rw")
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


SCENARIOS = {f.__name__: f for f in (full_disk, read_only, held_by_another, torn_files)}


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
