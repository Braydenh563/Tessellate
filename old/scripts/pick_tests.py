"""Pick the tests a change can break, most likely first, within a time limit (L-general-3701).

    python scripts/pick_tests.py BASE [--minutes 10]   # the test files, one a line; what was left out goes to stderr
    python scripts/pick_tests.py --fetch               # the map of the last CI run (gate.sh does this once a day)
    python scripts/pick_tests.py --build FOLDER        # join the files tests/_test_map.py wrote into the map

`gate.sh --changed` picked by file name: every test with a changed file's stem in it, up to 1,827 files, which ran out
of time before it reached the ones that mattered. What says a test can break here is what it does:

- it runs a Python function the change touches (the map: recorded by every CI run, tests/_test_map.py);
- it quotes words the change took out of the source;
- it names a function, id, class or file the change touches.

Each counts for more the fewer tests share it, so a helper every test runs says little and a name two tests know says
a lot. They are taken by score for each second they cost until the limit is full on this machine's cores: two thirds of
the suite's files take under a second, and one slow browser test costs as much as a thousand of them. On the twenty
newest red CI runs of 2026-12-22 (whole pushes, up to 480 files changed) this finds what HISTORY.md says under L-general-3701.
A changed test, and one that names a changed function or file, is never dropped for a low score, only for time.
"""

from __future__ import annotations

import argparse
import ast
import functools
import gzip
import io
import json
import os
import re
import shutil
import subprocess
import sys
import time
import zipfile
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MAP = ROOT / ".gate" / "test_map.json.gz"
#: A function this many test files run is run by nearly every test that starts the app: it picks nothing.
EVERYWHERE = 400
SOURCES = ("src", "scripts", "frontend", ".github", "packaging", "docker", "docs", "*.md", "*.toml", "*.txt", "scratchpad/ui-sweeps",
           ":!docs/roadmap", ":!docs/changelog", ":!CHANGELOG.md", ":!frontend/vendor")
WORD = re.compile(r"[A-Za-z_$][\w$-]{3,}")
QUOTED = re.compile(r"\"((?:[^\"\\\n]|\\.){6,})\"|'((?:[^'\\\n]|\\.){6,})'")
FUNCTION_LINE = re.compile(r"(?:function\s*\*?\s+|^\s*(?:async\s+)?def\s+|(?:const|let|var)\s+)([\w$]{4,})")
#: Seconds of a file no run has timed yet.
UNTIMED = 3.0
#: A test that shares less than this with the change is left to CI.
FLOOR = 0.1
#: What any file costs besides its tests: found, read, its app started. 3,422 files said to be 10 min took 16 on 4 cores.
START = 0.45
#: A name more test files than this hold is a word, not a name.
A_NAME = 60


def _git(*args: str) -> str:
    done = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, errors="replace", check=False)
    if done.returncode:
        sys.exit(f"pick_tests: git {args[0]}: {done.stderr.strip()[:200]}")
    return done.stdout


class Change:
    """What a diff touches: its files, the words on each side, and the head's changed line numbers."""

    def __init__(self, diff: str) -> None:
        self.files: set[str] = set()
        self.lines: dict[str, set[int]] = defaultdict(set)
        self.around: set[str] = set()
        old, new, name, at = [], [], "", 0
        for line in diff.split("\n"):
            if line.startswith(("--- a/", "+++ b/")):
                name = line[6:].strip()
                self.files.add(name)
            elif line.startswith("@@"):
                found = re.match(r"@@ -\S+ \+(\d+)(?:,(\d+))? @@ ?(.*)", line)
                if found:
                    at = int(found.group(1))
                    self.lines[name].add(max(at, 1))
                    self.around |= set(FUNCTION_LINE.findall(found.group(3)))
            elif line.startswith("+") and not line.startswith("+++"):
                self.lines[name].add(at)
                at += 1
                new.append(line[1:])
            elif line.startswith("-") and not line.startswith("---"):
                old.append(line[1:])
        self.old, self.new = "\n".join(old), "\n".join(new)
        self.words_old, self.words_new = set(WORD.findall(self.old)), set(WORD.findall(self.new))


def functions(source: str) -> list[tuple[int, int, str]]:
    """(first line, last line, qualified name) of each function, named as a code object names itself."""
    out: list[tuple[int, int, str]] = []

    def walk(node: ast.AST, prefix: str) -> None:
        for child in ast.iter_child_nodes(node):
            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                first = min([child.lineno, *(d.lineno for d in child.decorator_list)])
                out.append((first, child.end_lineno or first, prefix + child.name))
                walk(child, f"{prefix}{child.name}.<locals>.")
            elif isinstance(child, ast.ClassDef):
                walk(child, f"{prefix}{child.name}.")
            else:
                walk(child, prefix)

    walk(ast.parse(source), "")
    return out


def touched(change: Change, read) -> set[str]:
    """The Python functions a change touches, as the map names them; a changed module-level name touches the functions
    of its file that use it."""
    out: set[str] = set()
    for name, lines in change.lines.items():
        source = read(name) if name.endswith(".py") and name.startswith(("src/", "scripts/")) else None
        if not source:
            continue
        try:
            spans = functions(source)
        except SyntaxError:
            continue
        text = source.split("\n")
        loose: set[str] = set()
        for n in lines:
            inside = [q for a, b, q in spans if a <= n <= b]
            out |= {f"{name}::{q}" for q in inside}
            if not inside and n <= len(text):
                loose |= set(re.findall(r"^([A-Za-z_]\w{3,})\s*(?::[^=]+)?=", text[n - 1]))
        for a, b, q in spans:
            if loose and loose & set(WORD.findall("\n".join(text[a - 1:b]))):
                out.add(f"{name}::{q}")
    return out


def scores(change: Change, tests: dict[str, str], ran: dict[str, list[str]], read) -> dict[str, float]:
    """Each test file's score: the sum over what it shares with the change of one over how many files share it."""
    score: dict[str, float] = defaultdict(float)
    for f in touched(change, read):
        who = [t for t in ran.get(f, ()) if t in tests]
        for t in who:
            score[t] += 1 / len(who)
    gone = change.words_old - change.words_new
    stems = {Path(f).stem for f in change.files if not f.startswith("tests/")} | {Path(f).name for f in change.files}
    interesting = change.words_old | change.words_new | change.around | stems
    holds: dict[str, list[str]] = defaultdict(list)

    @functools.lru_cache(maxsize=None)
    def taken_out(said: str) -> bool:
        whole = WORD.findall(said)
        # The words between its first and last are whole ones, looked up in a set: a push of 60,000 lines is slow to search.
        return change.words_old.issuperset(whole[1:-1]) and said in change.old and said not in change.new
    for t, text in tests.items():
        words = set(WORD.findall(text))
        for w in words & interesting:
            holds[w].append(t)
        # A quoted text of the test that stood in the lines taken out and stands in none put in.
        if words & change.words_old:
            for m in QUOTED.finditer(text):
                said = (m.group(1) or m.group(2)).replace('\\"', '"').replace("\\'", "'").split("\\n")[0]
                if len(said) >= 6 and taken_out(said):
                    score[t] += 1.0
                    break
    named = stems | change.around | set(FUNCTION_LINE.findall(change.old + "\n" + change.new))
    for w, who in holds.items():
        weight = (2.0 if w in gone or w in stems else 1.0) / len(who)
        if w in named and len(who) <= A_NAME:
            weight = max(weight, FLOOR)
        for t in who:
            score[t] += weight
    for t in change.files & set(tests):
        score[t] += 1000.0
    return score


def pick(score: dict[str, float], secs: dict[str, float], limit: float) -> tuple[list[str], list[str]]:
    """The files worth most for their seconds that fit in `limit`, and those left out. A changed test file is always in."""
    def cost(t: str) -> float:
        return secs.get(t, UNTIMED) + START

    taken, left, used = [], [], 0.0
    for t in sorted(score, key=lambda t: (score[t] < 1000, -score[t] / cost(t), t)):
        if score[t] >= 1000 or (score[t] >= FLOOR and used + cost(t) <= limit):
            taken.append(t)
            used += cost(t)
        else:
            left.append(t)
    return taken, left


def build(folder: Path) -> dict:
    """The map: each function's test files, and each test file's seconds."""
    ran: dict[str, set[str]] = defaultdict(set)
    secs: dict[str, float] = defaultdict(float)
    for f in sorted(folder.rglob("map-*.json")):
        part = json.loads(f.read_text(encoding="utf-8"))
        for test, names in part["ran"].items():
            for name in names:
                ran[name].add(test)
        for test, s in part["secs"].items():
            secs[test] += s
    return {"ran": {n: sorted(t) for n, t in ran.items() if len(t) <= EVERYWHERE}, "secs": {t: round(s, 2) for t, s in secs.items()}}


def save(found: dict) -> None:
    MAP.parent.mkdir(exist_ok=True)
    with gzip.open(MAP, "wt", encoding="utf-8") as f:
        json.dump(found, f)


def fetch() -> bool:
    """The newest CI run's map, through `gh api`. False when there is none or GitHub is out of reach."""
    repo = re.sub(r"^.*[:/]([^/]+/[^/]+?)(?:\.git)?$", r"\1", _git("remote", "get-url", "origin").strip())

    def api(path: str) -> bytes:
        return subprocess.run(["gh", "api", f"repos/{repo}/actions/{path}"], capture_output=True, check=False, timeout=60).stdout

    try:
        parts = json.loads(api("artifacts?per_page=100"))["artifacts"]
        parts = [a for a in parts if a["name"].startswith("test-map-") and not a["expired"]]
        runs: dict[int, list[dict]] = defaultdict(list)
        for a in parts:
            runs[a["workflow_run"]["id"]].append(a)
        whole = max(len(r) for r in runs.values())  # a run still going has sent some of its parts
        folder = MAP.parent / "test-map"
        shutil.rmtree(folder, ignore_errors=True)
        for a in next(r for r in runs.values() if len(r) == whole):
            zipfile.ZipFile(io.BytesIO(api(f"artifacts/{a['id']}/zip"))).extractall(folder / a["name"])
        save(build(folder))
    except (OSError, ValueError, KeyError, IndexError, subprocess.TimeoutExpired, zipfile.BadZipFile) as why:
        print(f"pick_tests: no map from CI ({type(why).__name__}); picking by words alone", file=sys.stderr)
        return False
    return True


def the_map() -> dict:
    if not MAP.exists() or time.time() - MAP.stat().st_mtime > 86400:
        fetch()
    if not MAP.exists():
        return {"ran": {}, "secs": {}}
    with gzip.open(MAP, "rt", encoding="utf-8") as f:
        return json.load(f)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("base", nargs="?")
    ap.add_argument("--minutes", type=float, default=10.0)
    ap.add_argument("--fetch", action="store_true")
    ap.add_argument("--build", type=Path)
    a = ap.parse_args()
    if a.build:
        save(build(a.build))
        return 0
    if a.fetch:
        return 0 if fetch() else 1
    change = Change(_git("diff", "-U0", "--no-renames", "--no-color", a.base, "--", *SOURCES, "tests"))
    new = [f for f in _git("ls-files", "--others", "--exclude-standard").split("\n") if f]
    change.files |= set(new)
    tests = {f"tests/{p.name}": p.read_text(encoding="utf-8") for p in (ROOT / "tests").glob("test_*.py")}

    def read(name: str) -> str | None:
        return (ROOT / name).read_text(encoding="utf-8") if (ROOT / name).exists() else None

    known = the_map()
    score = scores(change, tests, known["ran"], read)
    taken, left = pick(score, known["secs"], a.minutes * 60 * (os.cpu_count() or 1))
    print("\n".join(sorted(taken)))
    MAP.parent.mkdir(exist_ok=True)
    (MAP.parent / "left_to_ci.txt").write_text("\n".join(left) + "\n", encoding="utf-8")
    print(f"pick_tests: {len(taken)} files, about {sum(known['secs'].get(t, UNTIMED) + START for t in taken) / 60 / (os.cpu_count() or 1):.1f} min;"
          f" {len(left)} less likely left to CI (.gate/left_to_ci.txt)", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
