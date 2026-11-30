"""LEDGER L-world-class-909 (audit 1031 AR3): the composer's boundary, counted.

The composer (ARCHITECTURE 4b) is 114 flat `ai/composer*.py` files, a second
app inside the app. Moving them into a package would rewrite every import and
test for no change in behaviour, so the decision taken (INBOX, recommendation)
is to hold the edge by number and let it only shrink:

- the composer never reaches up into `tessellate.api` (a route calls it, never
  the other way round);
- the files outside it that import any `composer*` module, and the distinct
  composer modules they reach, may only fall (the front door is `composer`,
  `composer_compose`, `composer_frame` and the few others the chat routes call);
- the non-composer modules it imports (its dependencies) may only fall.

Lazy imports inside functions count: they are the project's way round a cycle
and still an edge.

Reads source text because the boundary is a rule about which module imports which, and the import lines are the thing counted.
"""

from __future__ import annotations

import ast
import re
from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "src" / "tessellate"
AI = SRC / "ai"

#: 2026-11-29 (L-world-class-909), counted with lazy imports.
OUTSIDE_IMPORTERS_CAP = 60
COMPOSER_MODULES_REACHED_CAP = 63
DEPENDENCIES_CAP = 63


def _modules(path: Path) -> set[str]:
    found: set[str] = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if (
            isinstance(node, ast.ImportFrom)
            and node.module
            and node.module.startswith("tessellate")
        ):
            if node.module == "tessellate.ai":
                found.update(f"tessellate.ai.{a.name}" for a in node.names)
            else:
                found.add(node.module)
        elif isinstance(node, ast.Import):
            found.update(a.name for a in node.names if a.name.startswith("tessellate"))
    return found


def _scan():
    inside = {p for p in AI.glob("composer*.py")}
    reached: set[str] = set()
    importers: set[str] = set()
    deps: set[str] = set()
    upward: list[str] = []
    for path in SRC.rglob("*.py"):
        for mod in _modules(path):
            to_composer = mod.startswith("tessellate.ai.composer")
            if path in inside:
                if mod == "tessellate.api" or mod.startswith("tessellate.api."):
                    upward.append(f"{path.name} imports {mod}")
                if not to_composer:
                    deps.add(mod)
            elif to_composer:
                reached.add(mod)
                # chat_service_*.py are pieces carved out of chat_service.py (L-world-class-921
                # carve): one front door split across files, not new edges.
                key = path.relative_to(SRC).as_posix()
                importers.add(re.sub(r"^api/chat_service_\w+\.py$", "api/chat_service.py", key))
    return upward, importers, reached, deps


def test_the_composer_never_imports_the_api():
    upward, *_ = _scan()
    assert not upward, upward


def test_the_composer_boundary_only_shrinks():
    _, importers, reached, deps = _scan()
    assert len(importers) <= OUTSIDE_IMPORTERS_CAP, (
        f"{len(importers)} files outside import a composer module"
    )
    assert len(reached) <= COMPOSER_MODULES_REACHED_CAP, (
        f"{len(reached)} composer modules are imported from outside"
    )
    assert len(deps) <= DEPENDENCIES_CAP, f"the composer imports {len(deps)} non-composer modules"
