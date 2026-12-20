"""Source text: the rule is about which files start a thread, pool or task, and the source calls are the thing counted.

LEDGER L-world-class-910 (audit 1031 AR6): background work has one home.

Jobs were six modules (HISTORY 1502); `core/jobs.py` now holds the one `Job`
type, the pool and `jobs.thread`, `jobstore.py` the durable table,
`jobruns*.py` the run ledger and `background.py` the registry of long-lived
workers. This holds the line: a thread, a pool or a loop task is started only
by `core/jobs.py`, or by a file below that has a reason that is not a job (a
socket server, a helper process, a pool that lives for one request). A new
caller enqueues a job instead.
"""

from __future__ import annotations

import ast
from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "src" / "tessellate"

#: Files allowed to start their own thread, pool or task, with the reason.
ALLOWED = {
    "core/jobs.py": "the home",
    "core/jobstore.py": "the durable table's one lease timer, part of the home",
    "core/deadline.py": "the request deadline timer",
    "ai/captions_process.py": "the caption helper's idle-stop timer",
    "core/lanserve.py": "the LAN socket server's peek pool",
    "core/lanlive.py": "the LAN live view's blocking calls",
    "ai/captions_helper.py": "a separate helper process watching its stdin",
    "ai/tools/tool_web.py": "a pool that lives for one tool round",
    "ai/ollama_pull.py": "a model download's socket reader, so Stop and a quiet beat reach the pull (L-chat-812)",
    "core/hotkey.py": "the Windows hotkey's message loop: RegisterHotKey binds to the thread that calls it (L-general-999)",
}
_SPAWN = {
    "Thread",
    "ThreadPoolExecutor",
    "ProcessPoolExecutor",
    "Timer",
    "create_task",
    "run_in_executor",
}


def _spawns(path: Path) -> list[int]:
    lines = []
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Call):
            f = node.func
            name = f.attr if isinstance(f, ast.Attribute) else getattr(f, "id", "")
            if name in _SPAWN:
                lines.append(node.lineno)
    return lines


def test_only_the_home_and_named_exceptions_start_background_work():
    strays = {}
    for path in sorted(SRC.rglob("*.py")):
        rel = path.relative_to(SRC).as_posix()
        if rel in ALLOWED:
            continue
        lines = _spawns(path)
        if lines:
            strays[rel] = lines
    assert not strays, f"a thread, pool or task started outside jobs.py (enqueue a job): {strays}"


def test_each_exception_still_spawns():
    idle = [rel for rel in ALLOWED if not _spawns(SRC / rel)]
    assert not idle, f"drop these from ALLOWED, they spawn nothing now: {idle}"
