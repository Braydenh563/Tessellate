"""`ai` sits below `api` (L-general-3734): it never imports a route or anything beside one.

What an act and a route both do lives in `entry` or `core`, and both call it.
`STILL_UP` is what is left to move; it only shrinks, and a new import fails.
"""

from __future__ import annotations

import ast
from pathlib import Path

AI = Path(__file__).resolve().parents[1] / "src" / "tessellate" / "ai"

STILL_UP: dict[str, set[str]] = {
    "app_acts.py": {"sample_seed", "settings_apply", "study_sets", "wb_boards"},
    "board_acts.py": {"wb_board", "wb_model"},
    "commands.py": {"routes_meetings"},
    "currency_update.py": {"wb_import"},
    "open_acts.py": {"wb_boards"},
    "task_acts.py": {"routes_reminders"},
    "tools/board_edit.py": {"routes_board_library", "routes_whiteboard"},
    "tools/everything.py": {"routes_whiteboard"},
    "tools/notebook_actions.py": {"routes_entries", "routes_files_exports", "routes_settings_transfer", "settings_apply", "wb_boards"},
    "tools/tool_write.py": {"routes_note_tasks"},
    "tools/whiteboard.py": {"routes_map_from_notes", "routes_whiteboard"},
    "topic_acts.py": {"routes_graph"},
}


def _reached(path: Path) -> set[str]:
    """Every `tessellate.api` module (or name from the package) a file imports."""
    found: set[str] = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            found.update(a.name for a in node.names if a.name.split(".")[:2] == ["tessellate", "api"])
            continue
        if not isinstance(node, ast.ImportFrom):
            continue
        module = node.module or ""
        if node.level:
            here = ["tessellate", "ai", *path.relative_to(AI).parent.parts]
            module = ".".join(here[: len(here) - node.level + 1] + ([module] if module else []))
        if module == "tessellate":
            found.update("tessellate.api" for a in node.names if a.name == "api")
        elif module == "tessellate.api":
            found.update(f"tessellate.api.{a.name}" for a in node.names)
        elif module.startswith("tessellate.api."):
            found.add(module)
    return {name.removeprefix("tessellate.api.") for name in found}


def test_ai_imports_nothing_from_api_beyond_what_is_left_to_move():
    found = {p.relative_to(AI).as_posix(): r for p in AI.rglob("*.py") if (r := _reached(p))}
    assert found == STILL_UP
