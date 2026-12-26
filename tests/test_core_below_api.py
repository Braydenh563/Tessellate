"""Source text: which way imports run is a fact of the source that no request can show.

`core` sits below `api` (L-general-7876): it never imports a route or anything beside one, and it
names no `api` function for something else to import on its behalf (`"module:function"`).
"""

from __future__ import annotations

import ast
import re
from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "src"
CORE = SRC / "tessellate" / "core"


def _imported(path: Path, node: ast.AST) -> list[str]:
    """The dotted names one import statement reaches, relative ones spelled out."""
    if isinstance(node, ast.Import):
        return [a.name for a in node.names]
    if not isinstance(node, ast.ImportFrom):
        return []
    module = node.module or ""
    if node.level:
        here = list(path.relative_to(SRC).parts[:-1])
        module = ".".join(here[: len(here) - node.level + 1] + ([module] if module else []))
    return [f"{module}.{a.name}" for a in node.names]


def _reached(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    # A moved handler's old name stays as data: a saved job row may still say it (`RENAMED_TARGETS`, its keys only).
    old_names = {
        id(key)
        for node in ast.walk(tree)
        if isinstance(node, ast.AnnAssign) and getattr(node.target, "id", "") == "RENAMED_TARGETS"
        for key in node.value.keys
    }
    found: set[str] = set()
    for node in ast.walk(tree):
        found.update(n for n in _imported(path, node) if re.match(r"tessellate\.api(\.|$)", n))
        if isinstance(node, ast.Constant) and isinstance(node.value, str) and id(node) not in old_names:
            if re.fullmatch(r"tessellate\.api\.\w+:[\w.]+", node.value):
                found.add(node.value)
    return found


def test_core_imports_nothing_from_api():
    """Source text: an import that runs the wrong way answers every request the same as one that does not."""
    found = {p.relative_to(CORE).as_posix(): sorted(r) for p in CORE.rglob("*.py") if (r := _reached(p))}
    assert found == {}
