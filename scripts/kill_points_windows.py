"""`scripts/kill_points.py` where there is no `fork`: each step is a process of
its own, ended with `taskkill /F` on its own id at the Nth write (L-general-6552).

    python scripts/kill_points_windows.py [--points N] [scenario ...]

At most N writes of each scenario are tried, spread from the first to the last.
Exit code 1 when a kill lost something. Runs on Linux too, with SIGKILL.
"""

from __future__ import annotations

import functools
import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts"), str(ROOT)]

import kill_points  # noqa: E402

#: The ones a person's computer is most likely to stop in.
DEFAULT = ("save", "edit", "doc", "attach", "import", "backup", "restore", "restore_zip", "migrate")
#: What a killed child ends with: `taskkill /F` gives 1, a signal its number.
KILLED = 1 if os.name == "nt" else -9


#: Written by the child just before it ends itself: `KILLED` alone is also a traceback's exit on Windows.
_MARK = ".killed"
_mark_path = ""


def _end_myself(pid: int, _signal: int) -> None:
    Path(_mark_path).write_bytes(b"")
    if os.name == "nt":
        subprocess.run(["taskkill", "/F", "/PID", str(os.getpid())], capture_output=True, check=False)
        time.sleep(30)
        os._exit(3)  # taskkill did not end it: not `KILLED`, so the run says so
    _kill(os.getpid(), 9)


_kill = os.kill


def _keep_replies(name: str) -> list[str]:
    """What the app answered the step's writes, so a step that did nothing says why."""
    replies: list[str] = []
    step = kill_points.SCENARIOS[name]

    def heard(client, box: Path) -> None:  # noqa: ANN001
        send = client.request

        def request(method: str, url, **more):  # noqa: ANN001, ANN003, ANN202
            reply = send(method, url, **more)
            if method != "GET":
                replies.append(f"{method} {url} {reply.status_code} {reply.text[:300]}")
            return reply

        client.request = request
        step(client, box)

    kill_points.SCENARIOS[name] = heard
    return replies


def child(spec: dict) -> None:
    """One job in this process; its answer as the file `spec["out"]`."""
    job, folder, answer = spec["job"], Path(spec["folder"]), {}
    #: The warm-up's throwaway folder may still be written to as it is removed.
    tempfile.TemporaryDirectory = functools.partial(tempfile.TemporaryDirectory, ignore_cleanup_errors=True)
    if job != "look":
        #: `load` registers a hook for forks; Windows has no fork and no such call.
        os.register_at_fork = getattr(os, "register_at_fork", lambda **_: None)
        kill_points.load()
        #: A thread of `load` may build the state again for its own throwaway folder, and the app opened for the job
        #: then kept that one: an empty notebook, so `edit` found no note to change. A process of its own on Windows only.
        from tessellate.core import deps

        os.environ["TESSELLATE_DATA_DIR"] = str(folder)
        deps.reset_app_state()
    kill_points._child = lambda work: (0, work())
    if job == "seed":
        kill_points.seed(folder)
    elif job == "prepare":
        kill_points.prepare(spec["name"], folder, Path(spec["box"]))
    elif job == "look":
        answer = kill_points.look(folder)
        #: Files only: a folder is 0 bytes to Windows, so `backup-files` read as an empty backup after every kill.
        #: Nor a `.partial`: the backup cut off before its first byte, never listed and swept at a later start.
        answer["empty_backups"] = [n for n in answer["empty_backups"] if (folder / "backups" / n).is_file() and not n.endswith(".partial")]
    elif job == "reopen":
        answer = kill_points.reopen(folder)[1]
    else:
        global _mark_path
        _mark_path = spec["out"] + _MARK
        signal.SIGKILL = getattr(signal, "SIGKILL", 9)
        os.kill = _end_myself
        replies = _keep_replies(spec["name"])
        answer = kill_points.run_step(spec["name"], folder, Path(spec["box"]), spec["at"], "kill")[1]
        answer["replies"] = replies
    Path(spec["out"]).write_text(json.dumps(answer), encoding="utf-8")
    sys.stdout.flush()
    os._exit(0)  # the app's late threads are not waited for


def ask(job: str, folder: Path, **more) -> tuple[int, dict]:  # noqa: ANN003
    handle, out = tempfile.mkstemp(suffix=".json")
    os.close(handle)
    spec = {"job": job, "folder": str(folder), "out": out, **more}
    try:
        done = subprocess.run([sys.executable, __file__, "--child", json.dumps(spec)], cwd=ROOT,
                              capture_output=True, text=True, errors="replace", timeout=300, check=False)
        text = Path(out).read_text(encoding="utf-8")
        answer = json.loads(text) if text else {"error": done.stderr.strip()[-300:]}
        if Path(out + _MARK).exists():
            answer["killed"] = True
        elif job == "step" and done.returncode != 0:
            answer["stderr"] = done.stderr.strip()[-600:]
        return done.returncode, answer
    finally:
        os.unlink(out)
        Path(out + _MARK).unlink(missing_ok=True)


def must(job: str, folder: Path, **more) -> dict:  # noqa: ANN003
    code, answer = ask(job, folder, **more)
    assert code == 0, (job, code, answer)
    return answer


def run(name: str, base: Path, points: int) -> int:
    box = Path(tempfile.mkdtemp(prefix=f"kill-{name}-"))
    try:
        start = box / "start"
        shutil.copytree(base, start)
        must("prepare", start, name=name, box=str(box))
        before = must("look", start)
        dry = box / "dry"
        shutil.copytree(start, dry)
        said = must("step", dry, name=name, box=str(box), at=0)
        after = must("look", dry)
        assert name in kill_points.SAME_WORDS or after != before, f"{name} did nothing: {said.get('replies')}"
        steps, log = said["count"], said["log"]
        tried = min(points, steps)
        chosen = sorted({1 + round(n * (steps - 1) / max(tried - 1, 1)) for n in range(tried)})

        def one(at: int) -> tuple[int, str, str]:
            lane = box / f"at{at}"
            shutil.copytree(start, lane)
            try:
                code, answer = ask("step", lane, name=name, box=str(box), at=at)
                #: A run that made fewer writes than the dry one ends by itself.
                killed = code == KILLED and answer.get("killed")
                if not killed and not (code == 0 and answer.get("count", at) < at):
                    return at, log[at - 1], f"the step ended {code}, not by the kill: {answer}"
                #: Reopened first, as `kill_points.py` does: what start-up recovery finishes is part of the state.
                opened = ask("reopen", lane)
                now = must("look", lane)
                now["notes"] = [n for n in now["notes"] if n[0] != "written after"]
                return at, log[at - 1], kill_points.verdict(name, "kill", before, after, now, opened)
            finally:
                shutil.rmtree(lane, ignore_errors=True)

        with ThreadPoolExecutor(kill_points.LANES) as pool:
            bad = [row for row in pool.map(one, chosen) if row[2]]
        print(f"{name:12} killed at {len(chosen):2} of {steps:3} writes, lost {len(bad)}", flush=True)
        for at, where, wrong in bad[:8]:
            print(f"    write {at} [{where}]: {wrong}", flush=True)
        return len(bad)
    finally:
        shutil.rmtree(box, ignore_errors=True)


def main(argv: list[str]) -> int:
    if argv[:1] == ["--child"]:
        child(json.loads(argv[1]))
    points = 8
    if argv[:1] == ["--points"]:
        points, argv = int(argv[1]), argv[2:]
    unknown = [a for a in argv if a not in kill_points.SCENARIOS]
    if unknown:
        print(f"not known: {' '.join(unknown)}\n{__doc__}")
        return 2
    base = Path(tempfile.mkdtemp(prefix="kill-base-"))
    try:
        must("seed", base)
        lost = sum(run(name, base, points) for name in argv or DEFAULT)
    finally:
        shutil.rmtree(base, ignore_errors=True)
    return 1 if lost else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
