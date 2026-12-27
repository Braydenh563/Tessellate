"""Who the changes being made right now belong to (`core/events.py`), apart so the tables' own listeners can ask."""

from __future__ import annotations

from contextvars import ContextVar

ACTOR_USER = "user"
#: An outside agent's writes and tool calls are `agent:<what>@<who>` (`events.agent_actor`).
ACTOR_AGENT_PREFIX = "agent:"

actor: ContextVar[str] = ContextVar("memorymap_event_actor", default=ACTOR_USER)


def current_actor() -> str:
    """Who the events being recorded right now belong to."""
    return actor.get()
