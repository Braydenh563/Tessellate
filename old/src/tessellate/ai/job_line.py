"""The one closing line of a job Atlas was started on (L-general-129).

A job that says "Atlas is reading this note…" owes the person a last line:
it finished, it found nothing to change, or no model was there to do it.
Tag and file said the first and then nothing at all with no model connected,
so the toast simply stopped. Every route that starts such a job answers with
`line(...)` in its reply and the page shows that one line.
"""

from __future__ import annotations

from tessellate.ai import model_errors

DONE, NOTHING, NO_MODEL = "done", "nothing", "no_model"


def outcome(changed: bool, model_ran: bool) -> str:
    """DONE when the job changed or suggested something, NOTHING when a model read it and found no change, else NO_MODEL."""
    if changed:
        return DONE
    return NOTHING if model_ran else NO_MODEL


def line(what: str, how: str) -> str:
    """The closing sentence for the job `what` ("Tag and file"), ended `how`."""
    if how == NO_MODEL:
        return model_errors.NO_MODEL_LINE
    if how == NOTHING:
        return f"{what} had nothing to change."
    return f"{what} is done."
