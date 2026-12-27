"""Per-request cost of the middleware stack, in process (INBOX 472).

Drives the real app over httpx's ASGI transport (no socket, no uvicorn), so
what is measured is the stack and the handler: N requests to each path,
best-of-three mean in milliseconds.

    TESSELLATE_DATA_DIR=/tmp/mm-me7 PYTHONPATH=src .venv/bin/python scratchpad/asgi_bench.py

Two more modes, each over a real uvicorn on PORT (default 8792), for
before/after numbers (L-general-6366); the data dir needs the password set:

    ... scratchpad/asgi_bench.py cold    # spawn to first answer, unlock, list
    ... scratchpad/asgi_bench.py paths   # search and Ask with no model, ms
"""

import asyncio
import json
import os
import statistics
import subprocess
import sys
import time

import requests

sys.path.insert(0, "src")
from tessellate.api.app import create_app  # noqa: E402

N = int(os.environ.get("N", "300"))
PATHS = [a for a in sys.argv[1:] if a.startswith("/")] or ["/health", "/chat/modes", "/entries?limit=20"]


PORT = int(os.environ.get("PORT", "8792"))
BASE = f"http://127.0.0.1:{PORT}"
RUNS = int(os.environ.get("RUNS", "5"))
ASK = ["what did I write about the dentist?", "when is the garden project meeting?", "how many notes mention travel?", "summarise my health notes"]
SEARCH = ["garden", "garden dentist", "Note 1234", "gardne", "\"reading health\"", "budget -travel", "invoi"]


def serve() -> subprocess.Popen:
    env = {**os.environ, "PYTHONPATH": "src", "TESSELLATE_NO_AUTO_INSTALL": "1"}
    return subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "tessellate.api.app:create_app", "--factory", "--port", str(PORT)],
        env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )


class Client(requests.Session):
    def request(self, method, url, **kwargs):  # noqa: ANN001, ANN003, ANN201  # paths are relative to BASE
        return super().request(method, BASE + url, timeout=300, **kwargs)


def first_answer(c: Client, server: subprocess.Popen) -> None:
    while server.poll() is None:
        try:
            c.get("/health")
            return
        except requests.ConnectionError:
            time.sleep(0.01)
    raise SystemExit("the server stopped before it answered")


def ms(call) -> float:  # noqa: ANN001
    start = time.perf_counter()
    call().raise_for_status()
    return (time.perf_counter() - start) * 1000


def unlock(c: Client) -> None:
    r = c.post("/auth/unlock", json={"password": os.environ.get("PW", "testpassword123")})
    r.raise_for_status()
    c.headers["X-Auth-Token"] = r.json()["token"]


def cold() -> None:
    rows: dict[str, list[float]] = {}
    for _ in range(RUNS):
        start = time.perf_counter()
        server = serve()
        try:
            with Client() as c:
                first_answer(c, server)
                rows.setdefault("spawn to first answer", []).append((time.perf_counter() - start) * 1000)
                #: TYPING=4: the lock screen sits while a password is typed.
                time.sleep(float(os.environ.get("TYPING", "0")))
                rows.setdefault("unlock", []).append(ms(lambda: c.post("/auth/unlock", json={"password": "testpassword123"})))
                unlock(c)
                rows.setdefault("first notes page", []).append(ms(lambda: c.get("/entries?limit=50")))
                rows.setdefault("spawn to first notes", []).append((time.perf_counter() - start) * 1000 - float(os.environ.get("TYPING", "0")) * 1000)
        finally:
            server.terminate()
            server.wait()
    for name, values in rows.items():
        print(f"{name:24s} {statistics.median(values):8.0f} ms  (median of {len(values)}, min {min(values):.0f})")


def paths() -> None:
    server = serve()
    try:
        with Client() as c:
            first_answer(c, server)
            unlock(c)
            time.sleep(float(os.environ.get("SETTLE", "20")))  # the warm-ups after an unlock
            for q in SEARCH:
                times = [ms(lambda: c.get("/search", params={"q": q})) for _ in range(5)]
                print(f"search {q!r:28s} {statistics.median(times):8.1f} ms")
            for q in ASK:
                times = []
                for _ in range(3):
                    start = time.perf_counter()
                    first = 0.0
                    with c.post("/chat/stream", json={"question": q}, stream=True) as r:
                        r.raise_for_status()
                        kinds = []
                        for line in r.iter_lines():
                            if not line:
                                continue
                            kinds.append(json.loads(line).get("type"))
                            if kinds[-1] in ("meta", "answer") and not first:
                                first = (time.perf_counter() - start) * 1000
                    times.append((first, (time.perf_counter() - start) * 1000))
                print(f"ask {q!r:40s} first {statistics.median(t[0] for t in times):7.0f}  done {statistics.median(t[1] for t in times):7.0f} ms")
    finally:
        server.terminate()
        server.wait()


async def main() -> None:
    import httpx  # this mode only

    app = create_app()
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://127.0.0.1") as c:
        r = await c.post("/auth/unlock", json={"password": os.environ.get("PW", "testpassword123")})
        h = {"X-Auth-Token": r.json()["token"]}
        for path in PATHS:
            best = None
            for _ in range(3):
                t = time.perf_counter()
                for _ in range(N):
                    await c.get(path, headers=h)
                ms = (time.perf_counter() - t) * 1000 / N
                best = ms if best is None else min(best, ms)
            print(f"{path:28} {best:6.2f} ms")


mode = sys.argv[1] if len(sys.argv) > 1 else ""
if mode in ("cold", "paths"):
    {"cold": cold, "paths": paths}[mode]()
else:
    asyncio.run(main())
