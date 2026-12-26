"""Source text: which names a module reads is only in its text; running every path that reads one is what missed it.

A name read off one of our own modules is there.

2026-12-22: one branch removed names nothing read while another began to read
two of them. Both were green; merged, the Library's All tab and one start-up
step would have failed the moment they ran. ruff cannot see a missing
`module.name`, so this imports each module and looks.
"""

from __future__ import annotations

import ast
import importlib
from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "src" / "tessellate"


def _module(name: str):  # noqa: ANN202
    try:
        return importlib.import_module(name)
    except ModuleNotFoundError as gone:
        if gone.name == name or not (gone.name or "").startswith("tessellate"):
            return None  # not a module, or one that needs a package this machine has not got
        raise


def missing_names(tree: ast.AST) -> list[str]:
    modules: dict[str, list] = {}
    missing = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.ImportFrom) or node.level or not (node.module or "").startswith("tessellate"):
            continue
        home = _module(node.module)
        for name in node.names if home else ():
            found = getattr(home, name.name, None) or _module(f"{node.module}.{name.name}")
            if found is None and not hasattr(home, name.name):
                missing.append(f"{node.lineno}: {node.module} has no {name.name}")
            elif isinstance(found, type(ast)):
                modules.setdefault(name.asname or name.name, []).append(found)
    own = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store)}
    own |= {n.arg for n in ast.walk(tree) if isinstance(n, ast.arg)}
    return missing + [
        f"{node.lineno}: {node.value.id} has no {node.attr}"
        for node in ast.walk(tree)
        if isinstance(node, ast.Attribute)
        and isinstance(node.value, ast.Name)
        and node.value.id in modules
        and node.value.id not in own
        and not any(hasattr(module, node.attr) for module in modules[node.value.id])
    ]


def test_every_name_read_off_a_module_is_there():
    missing = [
        f"{path.relative_to(SRC)}:{line}"
        for path in sorted(SRC.rglob("*.py"))
        for line in missing_names(ast.parse(path.read_text(encoding="utf-8")))
    ]
    assert not missing, missing


def test_the_check_sees_a_removed_name():
    tree = ast.parse("from tessellate.search import index_kinds\nindex_kinds._GONE\nfrom tessellate.core.clock import gone_too\n")
    assert missing_names(tree) == ["3: tessellate.core.clock has no gone_too", "2: index_kinds has no _GONE"]
