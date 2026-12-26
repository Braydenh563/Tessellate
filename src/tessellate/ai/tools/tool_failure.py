"""What `execute_tool` hands back when a handler raised (split from `tool_run.py` for its line cap).

Only `_common.ToolError` text is passed on, see that class; anything else is
an internal detail that goes to the log, and the caller gets the shape of the problem.
"""

from __future__ import annotations

import logging

from sqlalchemy.orm import Session

import tessellate.ai.tools._common as _common
from tessellate.core.logbuffer import safe_value


def handler_failure(session: Session, name: str, exc: Exception) -> dict:
    """The answer for a handler that raised: a ToolError's own words, else the shape of the problem (detail to the log)."""
    session.rollback()
    if isinstance(exc, _common.ToolError):
        # An explanation the handler wrote on purpose, safe to hand back.
        return exc.result(name)
    if isinstance(exc, (KeyError, TypeError, ValueError)):
        # A missing or wrong-typed argument, or a bug. Keep the detail here.
        logging.getLogger("tessellate.tools").warning(
            "tool %s failed on its arguments (%s)",
            safe_value(name, 40),
            type(exc).__name__,
            exc_info=True,
        )
        return {
            "error": (
                f"{name}: the arguments were missing something or were the "
                f"wrong type. Re-read the tool's schema and try once more."
            )
        }
    # The backstop: anything else a handler can raise (a SQLAlchemy error, a
    # filesystem error, a bug the branches above don't name) used to propagate
    # straight through: `agent.run_agent`'s tool loop has no try/except of its
    # own, so one bad call killed the whole SSE stream mid-turn, with no
    # rollback and no error the model or the user ever saw. A tool failing is
    # supposed to be a result the model can read and try something else with.
    logging.getLogger("tessellate.tools").error(
        "tool %s failed unexpectedly (%s)",
        safe_value(name, 40),
        type(exc).__name__,
        exc_info=True,
    )
    return {"error": f"{name}: something went wrong running this tool. Try a different approach."}
