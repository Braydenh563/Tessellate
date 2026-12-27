"""A real server on a fresh data dir and a node script driving it, for the tests that measure the running app."""

from __future__ import annotations

import json
import os
import shutil
import socket
import subprocess
import sys
import time
import urllib.request
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

import pytest

from tests._browsers import browser_run
from tests._wait import Patience

ROOT = Path(__file__).resolve().parents[1]


@contextmanager
def server(data: Path, *command: str) -> Iterator[dict[str, str]]:
    """A server started here, on a free port, over `data`: its environment, with its address as `BASE`. `command` is what
    runs it with, for one that is not plain uvicorn (`TESSELLATE_PORT` says where it listens)."""
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    env = {**os.environ, "PYTHONPATH": str(ROOT / "src"), "TESSELLATE_NO_AUTO_INSTALL": "1", "TESSELLATE_DATA_DIR": str(data), "TESSELLATE_PORT": str(port)}
    with (data / "server.log").open("w") as log:
        plain = ("-m", "uvicorn", "tessellate.api.app:create_app", "--factory", "--port", str(port))
        running = subprocess.Popen([sys.executable, *(command or plain)], env=env, stdout=log, stderr=log, cwd=ROOT)
        try:
            patience = Patience(60)
            while patience.left():
                assert running.poll() is None, (data / "server.log").read_text()[-2000:]
                try:
                    urllib.request.urlopen(f"http://127.0.0.1:{port}/auth/status", timeout=1)
                    break
                except OSError:
                    time.sleep(0.2)
            else:
                raise AssertionError("the server did not come up: " + (data / "server.log").read_text()[-2000:])
            yield {**env, "BASE": f"http://127.0.0.1:{port}"}
        finally:
            running.terminate()
            running.wait(timeout=20)


@contextmanager
def serving(data: Path) -> Iterator[dict[str, str]]:
    """The environment for a script that drives a server started here."""
    if not shutil.which("node"):
        pytest.skip("needs node")
    with server(data) as env:
        env |= {"SWEEPS": str(ROOT / "scratchpad" / "ui-sweeps"), "SCRATCH": str(data)}
        env.setdefault("PLAYWRIGHT_BROWSERS_PATH", "/opt/pw-browsers")
        env["NODE_PATH"] = os.pathsep.join(filter(None, [env.get("NODE_PATH", ""), "/opt/node22/lib/node_modules"]))
        yield env


def node(script: str, env: dict[str, str], timeout: float = 240, **more: str) -> dict | list:
    """`tests/<script>` run by node: the JSON of its last line."""
    done = browser_run(["node", str(ROOT / "tests" / script)], env={**env, **more}, capture_output=True, text=True, timeout=timeout)
    if done.returncode and ("Executable doesn't exist" in done.stderr or "Cannot find module" in done.stderr):
        pytest.skip("needs playwright and its browser")
    assert done.returncode == 0, f"{script}: {done.stderr[-2000:]}"
    return json.loads(done.stdout.strip().splitlines()[-1])


def run_node(data: Path, script: str, timeout: float = 240, **more: str) -> dict | list:
    with serving(data) as env:
        return node(script, env, timeout, **more)
