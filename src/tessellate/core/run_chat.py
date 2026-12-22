"""Which chat an answer landed in. The browser saves a turn after (or, at a
checkpoint, while) its answer streams, so the run cannot know the chat's id when
it starts; the save tells it."""

from __future__ import annotations

from tessellate.core import jobrun_log, jobruns, run_about

#: As much of a question as a run's title quotes.
QUOTE = 60


def quoted(question: object) -> str:
    """A question as a run's title quotes it: one line, a pasted trailing
    backslash or quote dropped, cut."""
    asked = " ".join(str(question or "").split()).strip("\\'\" ")
    return asked if len(asked) <= QUOTE else asked[: QUOTE - 1] + "…"


def saved(question: object, conversation_id: int) -> None:
    """Link the newest answer to this question with the chat it was saved in."""
    ending = f"'{quoted(question)}'"
    target = [["chat", conversation_id]]
    with jobruns._live_lock:
        live = next((r for r in reversed(jobruns._live) if r.kind == "generation" and r.title.endswith(ending)), None)
        if live is not None:
            live.about = run_about.joined(target, live.about)
            return
        done = next((r for r in reversed(jobruns._finished) if r["kind"] == "generation" and r["title"].endswith(ending)), None)
        if done is None or target[0] in done["about"]:
            return
        done["about"] = run_about.joined(target, done["about"])
    jobrun_log.link(done["run_id"], done["about"], jobruns.peek_database())
