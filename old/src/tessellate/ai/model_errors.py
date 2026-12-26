"""A failed model call, said once in the app's own words (L-general-124, 131).

A provider error carries the transport's text ("Ollama is not running at
http://127.0.0.1:11434", a model tag, a status line). That text belongs in the
log, never in a status line, a toast or a 500 with a traceback. Every route
that asks the model and shows a failure goes through here: a model that is
not answering is "No model is connected", any other refusal is one plain
line, and the raw error is a single warning in the log.
"""

from __future__ import annotations

import logging

from fastapi import HTTPException

from tessellate.ai import unreachable
from tessellate.ai.provider import ProviderError, SaidError
from tessellate.core.logbuffer import safe_value

logger = logging.getLogger("tessellate.model")

#: The line for a model that is not running or not reachable, the same words the composer uses.
NO_MODEL_LINE = "No model is connected. Start one in Settings, Models, then try again."
#: The line for a model that answered with a refusal or something unusable.
FAILED_LINE = "The AI couldn't finish that. Check that it is running and the model is installed in Settings, Models, then try again."


def is_down(error: BaseException) -> bool:
    """True when the model server is not answering: refused, dropped or "not running"."""
    return unreachable.server_unreachable(error) or (isinstance(error, ProviderError) and "not running" in str(error))


def plain(error: BaseException, what: str = "model call") -> str:
    """One line a person can read for `error`; the raw text goes to the log as a single warning."""
    logger.warning("%s failed: %s", what, safe_value(error))
    if isinstance(error, SaidError):
        return error.line
    return NO_MODEL_LINE if is_down(error) else FAILED_LINE


def refuse(error: BaseException, what: str = "model call") -> HTTPException:
    """The answer a route gives when the model could not be asked: 503 with the plain line, no traceback."""
    return HTTPException(status_code=503, detail=plain(error, what))
