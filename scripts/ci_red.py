"""Run again, here, every test CI's newest finished test jobs on a branch had red. Exit 1 while one is still red.

    python scripts/ci_red.py [branch]          # default: the branch this one follows, or this one
    python scripts/ci_red.py [branch] --list   # only name them

For whoever hands a base to workers or pushes one. On 2026-12-22 the shared base had 56 red tests and had had some red
for 58 hours: 613 of the 628 tests that went red in three days are outside the gate's lint set, so nothing said so
before a push, and every worker proved again that the reds were not its own. Running just those takes about half a
minute where the whole suite takes over an hour. It reads GitHub through `gh api`, from the newest run with a test job
finished, the others still going or not, and prints the commit that job tested: an older head's reds are never shown.
It cannot see a test in a job that has not finished.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
#: A colour code or a timestamp may come before the word; a parametrised id may hold spaces, and " - " starts the reason.
RED = re.compile(r"(?:^|\s|m)(?:FAILED|ERROR) (tests/[\w/.-]+\.py(?:::.+?)?)(?: - .*)?$")
#: The legs that run pytest; the browser jobs need an app and are not rerun here.
LEG = re.compile(r"^(?:Tests \(Python [\d.]+, leg \d+ of \d+\)|Tests \(PDF extra\)|Gate \(lint set\))$")


def red_tests(log: str) -> set[str]:
    """The test ids in the summary of one job's log."""
    log = re.sub(r"\x1b\[[\d;]*m", "", log)
    return {m.group(1).strip() for line in log.splitlines() if (m := RED.search(line))}


def finished_legs(jobs: list[dict]) -> list[dict]:
    """The jobs that ran pytest to its end. A running, cancelled or skipped one says nothing about the tests in it."""
    return [j for j in jobs if LEG.match(j["name"]) and j["conclusion"] in ("success", "failure")]


def _api(path: str) -> str:
    done = subprocess.run(["gh", "api", path], capture_output=True, text=True, check=False, cwd=ROOT)
    if done.returncode:
        sys.exit(f"ci_red: gh api {path}: {done.stderr.strip()[:200]}")
    return done.stdout


def _git(*args: str) -> str:
    return subprocess.run(["git", *args], capture_output=True, text=True, check=False, cwd=ROOT).stdout.strip()


def main() -> int:
    names = [a for a in sys.argv[1:] if not a.startswith("-")]
    branch = names[0] if names else (_git("rev-parse", "--abbrev-ref", "@{upstream}") or _git("rev-parse", "--abbrev-ref", "HEAD"))
    branch = branch.removeprefix("origin/")
    repo = re.sub(r"^.*[:/]([^/]+/[^/]+?)(?:\.git)?$", r"\1", _git("remote", "get-url", "origin"))
    runs = json.loads(_api(f"repos/{repo}/actions/workflows/ci.yml/runs?branch={branch}&per_page=20"))["workflow_runs"]
    for run in runs:
        jobs = json.loads(_api(f"repos/{repo}/actions/runs/{run['id']}/jobs?per_page=100"))["jobs"]
        if done := finished_legs(jobs):
            break
    else:
        print(f"ci_red: none of the last {len(runs)} CI runs on {branch} has finished a test job, so the state of this base is unknown")
        return 1
    red: set[str] = set()
    for job in done:
        if job["conclusion"] == "failure":
            red |= red_tests(_api(f"repos/{repo}/actions/jobs/{job['id']}/logs"))
    pending = sum(1 for j in jobs if LEG.match(j["name"]) and not j["conclusion"])
    going = f", {pending} test jobs still going, which may add more" if pending else ""
    print(f"ci_red: {branch} at {run['head_sha'][:10]} ({run['created_at']}): {len(red)} red in {len(done)} finished test jobs{going}")
    here = sorted(t for t in red if (ROOT / t.split("::")[0]).exists())
    if "--list" in sys.argv or not here:
        print("\n".join(here))
        return 1 if here else 0
    done = subprocess.run([sys.executable, "-m", "pytest", "-q", "-n", "4", "-p", "no:warnings", "--tb=line", *here],
                          cwd=ROOT, capture_output=True, text=True, check=False)
    # A test that has since been renamed or removed stops pytest before it starts; its file is run whole instead.
    if done.returncode == 4:
        files = sorted({t.split("::")[0] for t in here})
        done = subprocess.run([sys.executable, "-m", "pytest", "-q", "-n", "4", "-p", "no:warnings", "--tb=line", *files],
                              cwd=ROOT, capture_output=True, text=True, check=False)
    still = red_tests(done.stdout)
    print("\n".join(sorted(still)))
    print(done.stdout.strip().splitlines()[-1] if done.stdout.strip() else done.stderr[-400:])
    print("ci_red: still red here; fix these before handing out this base or pushing it" if done.returncode else "ci_red: all of them pass here")
    return 1 if done.returncode else 0


if __name__ == "__main__":
    sys.exit(main())
