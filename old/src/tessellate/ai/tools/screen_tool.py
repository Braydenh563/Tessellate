"""`find_on_screen`: the agent takes the person to a place in the app (L-chat-990).

A read: nothing in the notebook changes, so it asks for no consent card. What
it may reach is `ai/screen_places` (the catalogue's `tab` and `reveal` rows);
the page does the moving, inside a frame the person can stop (`screen-driver.js`).
"""

from __future__ import annotations

from sqlalchemy.orm import Session

from tessellate.ai import screen_places
from tessellate.ai.tools._common import ToolError, ToolSpec


def _find_on_screen(session: Session, args: dict) -> dict:  # noqa: ARG001
    asked = args.get("places")
    if isinstance(asked, str):
        asked = [asked]
    asked = [str(a) for a in asked or [] if str(a).strip()]
    if not asked:
        raise ToolError("Name a place to show, like Graph view or Reminders.")
    if len(asked) > screen_places.MAX_PLACES:
        raise ToolError(f"Show at most {screen_places.MAX_PLACES} places at a time.")
    steps = []
    for said in asked:
        try:
            steps.append(screen_places.resolve(said).step())
        except LookupError as near:
            hint = f" Closest: {near}." if str(near) else ""
            raise ToolError(f"No place in the app is called “{said[:60]}”.{hint}") from None
    names = ", ".join(step["name"] for step in steps)
    #: The page reports how each step ended against this walk id (`/screen-acts/steps`); the names are those asked of the page, not a report that it landed.
    return {"shown": [step["name"] for step in steps], "client": {"screen": steps, "walk": screen_places.issue(steps)}, "label": f"ph:compass Showing {names}"}


SCREEN_SPECS = (
    ToolSpec(
        "find_on_screen",
        "Take the person to a place in the app and ring it. Changes nothing. Places are names from Tools and features, like Graph view or Reminders.",
        {"type": "object", "properties": {"places": {"type": "array", "items": {"type": "string"}, "description": f"One to {screen_places.MAX_PLACES} place names, in order"}}, "required": ["places"]},
        _find_on_screen,
        skill_only=True,
    ),
)
