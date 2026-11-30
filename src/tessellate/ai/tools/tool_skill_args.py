"""The two checks `validate_run_skill` makes before a skill run starts: the name resolves, the inputs are declared.

Split from `tool_handoff.py` (complexity ratchet, L-world-class-843); that module keeps the validator and the
hand-off table. Imports run one way, down the layer list in `__init__.py`'s docstring.
"""

from __future__ import annotations

import json

from tessellate.ai import skills
from tessellate.ai.tools._common import ToolError, _clip
from tessellate.ai.tools.tool_turn import MAX_NAME_ECHO, MAX_SKILL_NAMES, _match_skill
from tessellate.core import deps


def _found_skill(catalog: list[dict], wanted: str) -> dict:
    """The catalog skill the name resolves to, or an error that hands back the names, or says one is held back."""
    skill = _match_skill(catalog, wanted)
    if skill is None:
        known = ", ".join(f"“{item['name']}”" for item in catalog[:MAX_SKILL_NAMES])
        raise ToolError(
            f"There is no skill called “{_clip(wanted, MAX_NAME_ECHO)}”. "
            + (f"The ones that exist are: {known}." if known else "There are none saved.")
            + " Call list_skills to see them, or don't run one."
        )
    held = skills.held_back_reason(deps.get_config(), skill["name"])
    if held:
        raise ToolError(
            f"“{skill['name']}” needs a larger model than the one in use: {held} "
            "Do the job step by step with your tools instead, or say so."
        )
    return skill


def _skill_values(skill: dict, raw: object) -> dict[str, str]:
    """The inputs the model gave that the skill declares, trimmed; an undeclared key is dropped silently."""
    if isinstance(raw, str):
        # A model that sent the whole object as a JSON string. Free to
        # recover, and the alternative is a run refused for a quoting mistake.
        try:
            raw = json.loads(raw)
        except ValueError:
            raw = None
    declared = {item["name"] for item in skill.get("inputs") or []}
    if not isinstance(raw, dict):
        return {}
    return {
        str(key): str(value or "").strip()[: skills.MAX_INPUT_VALUE]
        for key, value in raw.items()
        if str(key) in declared
    }
