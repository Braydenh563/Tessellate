"""The model's line for a conversation's held directives, set for one turn.

A leaf on purpose: the prompt builders (`memory.persona_with_memory`,
`help_chat._prompt_for`, `code_assist.build_messages`) read it, and
`chat_directives` (which reads the preference store and the persona phrases)
sets it, so the readers never import the heavy module back.
"""

from __future__ import annotations

from contextlib import contextmanager
from contextvars import ContextVar

_LIVE: ContextVar[str] = ContextVar("tessellate_held_directives", default="")


def prompt_line() -> str:
    """The line in force for the current turn, or "" outside one."""
    return _LIVE.get()


@contextmanager
def live(line: str):
    """`line` in force for a model call made inside the block."""
    token = _LIVE.set(line)
    try:
        yield
    finally:
        _LIVE.reset(token)
