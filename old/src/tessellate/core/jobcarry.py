"""What caused a thread's work, carried onto the thread (L-chat-559).

A new thread starts with none of it: the request in flight (a model call it
makes is named for it, "Write the dashboard greeting", not "AI request to
<model>"), the run being advanced (its lines go there) and who started the
work (`jobruns.started_by`). `carried` wraps a thread's target so it runs as
if called where the thread was started.
"""

from __future__ import annotations

import contextvars
from typing import Callable

from tessellate.core import jobruns


def carried(target: Callable[[], None]) -> Callable[[], None]:
    """`target`, wrapped to run on a new thread with its caller's context."""
    context = contextvars.copy_context()
    parent, started, why = jobruns.active(), jobruns.origin_now(), jobruns.why_now()

    def run() -> None:
        with jobruns.bound(parent), jobruns.started_by(started, why):
            context.run(target)

    return run
