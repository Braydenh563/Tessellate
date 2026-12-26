"""Source text: no top-level name in the Python source that nothing reads.

A function or a constant whose one mention is its own definition is a trap, not a spare: the filer's tuned
"clear lead" was read by nothing for weeks, and a helper that would have cleared a stale Stop was never called.
A name counts as read when its own module reads it again, or any other file imports it, reaches it as an attribute
or names it in quotes. Delete what this finds, or call it.
"""

from __future__ import annotations

import ast
import re
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src" / "tessellate"
READERS = ("src", "tests", "scripts", "scratchpad", "frontend/js", "tools")
_WORD = re.compile(r"\w+")
#: `module.name`, `"name"`, `'name'`, `"module:name"` (a job's handler).
_REACHED = re.compile(r"[.\"':](\w+)")
#: The names of an import, in brackets (a comment inside may hold brackets of its own) or on one line.
_IMPORTED = re.compile(r"^[ \t]*from [\w.]+ import (\((?:#[^\n]*\n|[^)#])*\)|[^\n]*)", re.M)


def _defined(tree: ast.Module) -> list[tuple[str, int]]:
    """The top-level names a module makes; a decorated one is registered by its decorator."""
    found = []
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            if not node.decorator_list:
                found.append((node.name, node.lineno))
        elif isinstance(node, (ast.Assign, ast.AnnAssign)):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            found += [(target.id, node.lineno) for target in targets if isinstance(target, ast.Name)]
    return [(name, line) for name, line in found if not name.startswith("__")]


def _reached(text: str) -> set[str]:
    names = set(_REACHED.findall(text))
    for block in _IMPORTED.findall(text):
        names.update(_WORD.findall(block))
    return names


def test_no_python_name_is_read_by_nothing():
    modules = {path: path.read_text(encoding="utf-8") for path in SRC.rglob("*.py")}
    reached: set[str] = set()
    for folder in READERS:
        for path in (ROOT / folder).rglob("*"):
            if path.suffix in (".py", ".js") and path != Path(__file__):
                reached |= _reached(modules.get(path) or path.read_text(encoding="utf-8", errors="ignore"))
    unread = []
    for path, text in modules.items():
        counts = Counter(_WORD.findall(text))
        unread += [f"{path.relative_to(ROOT)}:{line} {name}" for name, line in _defined(ast.parse(text)) if counts[name] == 1 and name not in reached]
    assert not unread, "\n".join(sorted(unread))
