#!/usr/bin/env python3
"""Count the tests that read source text instead of running behaviour
(L-general-9).

A source-text test is a test function whose body, or a module-level name it
uses, reads a file's text (`read_text(`, `app_js_text(`, `css_text(`). Some
are the only check there is (a CSS rule, a Dockerfile line); others stand in
for a behaviour test that was never written. A new one says which in its
docstring: scripts/gate.sh prints the counts and refuses a bare one added
since its base (`--new`), leaving the old ones as they are.

An old one that went red because its words were reworded is not reworded in turn
(L-general-3702: 81 were, in three days, and not one had found a fault). It
becomes a test of what the code does, or goes when another test covers that, or
its docstring gains "Source text:" and why the words are all there is to check.
`--new` refuses the fourth way: quoted words edited, and no such line.

    python scripts/source_text_tests.py              # the counts
    python scripts/source_text_tests.py --new BASE   # exit 1 on a bare one added since BASE
    python scripts/source_text_tests.py --baseline   # rewrite tests/source_text_baseline.txt

A source-text test FILE added after that baseline carries a module docstring
beginning "Source text:" that says why behaviour cannot be asserted
(`tests/test_source_text_docstrings.py` enforces it).
"""

from __future__ import annotations

import ast
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TESTS = ROOT / "tests"
BASELINE = TESTS / "source_text_baseline.txt"
FILE_READS = re.compile(r"\.read_text\(|app_js_text\(|\.read_bytes\(")
FILE_SOURCE = re.compile(r"frontend|\"src\"|'src'|src/tessellate|app_js_text|\.github|packaging|docker|(?<!search_)docs")
READS = re.compile(r"\b(?:read_text|app_js_text|css_text|html_text)\(")


def _tests(tree: ast.Module):
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name.startswith("test"):
            yield node
        elif isinstance(node, ast.ClassDef) and node.name.startswith("Test"):
            yield from (n for n in node.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name.startswith("test"))


def _reading(text: str) -> tuple[list[ast.FunctionDef], list[ast.FunctionDef]]:
    """(every test of the file, those that read source text)."""
    tree = ast.parse(text)
    tests = list(_tests(tree))
    if not READS.search(text):
        return tests, []
    lines = text.splitlines()

    def source(node: ast.AST) -> str:
        return "\n".join(lines[node.lineno - 1:node.end_lineno])

    readers = {
        target.id
        for node in tree.body
        if isinstance(node, ast.Assign) and READS.search(source(node))
        for target in node.targets
        if isinstance(target, ast.Name)
    } | {
        node.name
        for node in tree.body
        if isinstance(node, ast.FunctionDef) and not node.name.startswith("test") and READS.search(source(node))
    }
    return tests, [t for t in tests if READS.search(source(t)) or {n.id for n in ast.walk(t) if isinstance(n, ast.Name)} & readers]


def scan_file(name: str, text: str) -> tuple[int, int, list[str]]:
    """One test file's (tests, source-text tests, bare ones as file::name)."""
    total, reading = _reading(text)
    return len(total), len(reading), [f"{name}::{t.name}" for t in reading if not ast.get_docstring(t)]


def reworded_in(name: str, before: str, now: str) -> list[str]:
    """Source-text tests of one file whose quoted words changed and whose docstring does not say "Source text:"."""
    def quotes(test: ast.FunctionDef) -> set[str]:
        """The words looked for: `"..." in text`, `text.index("...")`, `text.count("...")`."""
        asked = [n.left for n in ast.walk(test) if isinstance(n, ast.Compare) and isinstance(n.ops[0], (ast.In, ast.NotIn))]
        asked += [n.args[0] for n in ast.walk(test) if isinstance(n, ast.Call) and n.args and isinstance(n.func, ast.Attribute)
                  and n.func.attr in ("index", "count")]
        return {a.value for a in asked if isinstance(a, ast.Constant) and isinstance(a.value, str)}

    old = {t.name: quotes(t) for t in _reading(before)[1]}
    return [f"{name}::{t.name}" for t in _reading(now)[1]
            if t.name in old and old[t.name] - quotes(t) and quotes(t) - old[t.name] and "Source text:" not in (ast.get_docstring(t) or "")]


def scan(root: Path = ROOT) -> tuple[int, int, list[str]]:
    """(tests, source-text tests, source-text tests without a docstring as file::name)."""
    total, reading, bare = 0, 0, []
    for path in sorted((root / "tests").glob("test_*.py")):
        t, r, b = scan_file(path.name, path.read_text(encoding="utf-8"))
        total, reading, bare = total + t, reading + r, bare + b
    return total, reading, bare


def new_bare(base: str, root: Path = ROOT) -> tuple[list[str], list[str]]:
    """What gate.sh refuses of the test files changed since `base` (a git ref): bare source-text tests that are not in
    it, and old ones whose quoted words were only edited. The rest are left as they are."""
    import subprocess

    def at_base(path: Path) -> str:
        done = subprocess.run(["git", "show", f"{base}:tests/{path.name}"], cwd=root, capture_output=True, text=True)
        return done.stdout if done.returncode == 0 else ""

    changed = subprocess.run(
        ["git", "diff", "--name-only", base, "--", "tests/"], cwd=root, capture_output=True, text=True,
    ).stdout.split()
    added, reworded = [], []
    for rel in changed:
        path = root / rel
        if not (path.name.startswith("test_") and path.suffix == ".py" and path.exists()):
            continue
        before, now = at_base(path), path.read_text(encoding="utf-8")
        old = set(scan_file(path.name, before)[2])
        added += [t for t in scan_file(path.name, now)[2] if t not in old]
        reworded += reworded_in(path.name, before, now)
    return added, reworded


def source_text_files() -> list[str]:
    """Test files that read source text (the file-level count the baseline lists)."""
    found = []
    for path in sorted(TESTS.glob("test_*.py")):
        text = path.read_text(encoding="utf-8", errors="replace")
        if FILE_READS.search(text) and FILE_SOURCE.search(text):
            found.append(path.name)
    return found


def main(argv: list[str]) -> int:
    if "--baseline" in argv:
        BASELINE.write_text("\n".join(source_text_files()) + "\n", encoding="utf-8")
    total, reading, bare = scan()
    print(f"source-text tests: {reading} of {total}, {len(bare)} without a docstring")
    if argv[:1] == ["--new"] and len(argv) == 2:
        added, reworded = new_bare(argv[1])
        for test in added:
            print(f"  new source-text test without a docstring saying why it cannot assert behaviour: {test}")
        for test in reworded:
            print(f"  source-text test reworded: test what it does, delete it if another test does, or say why in its docstring (Source text: ...): {test}")
        return 1 if added or reworded else 0
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
