"""**A thing still to do, told to Chat** ("I need to buy milk"): no question, so no search for the words in it. It is said
to be on the list already when it is, else a reminder is offered that a plain yes sets."""

from __future__ import annotations

import re

from sqlalchemy.orm import Session

from tessellate.ai import open_jobs, personal_pairs, promises_deeds, promises_read, task_acts, told_done
from tessellate.core.lazyre import lazy_compile

#: "I must admit", "I have to say", "I need to know": a figure of speech, or a thing to look for in the notes.
_LOOKS_FOR = lazy_compile(r"^(?:know|find|see|look|understand|remember|recall|check|learn|work out|figure|ask you|admit|say|agree|confess|be|have|get (?:to|a sense)|go through)\b", re.I)
_MUST = lazy_compile(r"^(?:i|we) (?:really |just |still |also )*(?:need to|have to|must|'ve got to|got to|gotta) ", re.I)

#: "Ring the optician, what did I say it was about": the errand sets the scene, and the question is what is asked.
_ENDS_ASKING = lazy_compile(
    r"(?:\b(?:what|when|where|who|whom|which|how|why)(?: \w+){0,2}|[,;](?: (?:and|but|so|or))?) (?:did|do|does|is|are|was|were|can|could|should|would|will|have|has|had)(?:n't)?"
    r" (?:i|you|we|he|she|they|it|there|the|my|our|your|his|her|their|that|this)\b"
    r"|\b(?:what|when|where|who|how|why)'s\b", re.I)


def read(question: str, now) -> tuple[str, bool] | None:  # noqa: ANN001
    """The job the message says is to be done, and whether it says when. None when it asks, tells more than that, or only
    may be one ("I want to learn Welsh", with no day)."""
    from tessellate.ai import reminder_parser, reminder_suggest

    said = " ".join((question or "").replace("’", "'").split()).rstrip(" .!")
    must = _MUST.match(said)
    lead = must or reminder_parser._INTENDS.match(said)  # noqa: SLF001
    job = said[lead.end():] if lead else ""
    if not job or len(said) > 160 or "?" in said or re.search(r"[.!;:]\s", said) or _ENDS_ASKING.search(job) or _LOOKS_FOR.match(job):
        return None
    dated = reminder_suggest.suggest(said, now) is not None
    return (job, dated) if must or dated else None


def promised(session: Session, question: str, now, title) -> str | None:  # noqa: ANN001
    """What Chat says to a promise told in one sentence ("I told Lena I'd send her the photos by Friday"): kept in a note it
    is followed like any other, so that is offered."""
    said = " ".join((question or "").split())
    if len(said) > 160 or "?" in said or _MUST.match(said) or len(promises_read.sentences(said)) != 1:
        return None
    made = next((line for line in promises_read.read_note(said, now) if line.kind == "makes" and line.side == promises_read.MINE), None)
    if made is None:
        return None
    if there := _listed(session, told_done.Deed(made.deed, made.words, said), title):
        return there
    due = f", due {made.due:%A} {made.due.day} {made.due:%B}" if made.due else ""
    return f"That is a promise to {made.who}{due}. In a note it stays on your list until it is kept.\n\n{told_done.SAVE}?"


def _listed(session: Session, deed: told_done.Deed | None, title) -> str | None:  # noqa: ANN001
    there = [i for i in task_acts.open_items(session, title) if deed and told_done.listed_already(deed, i)]
    return f"{told_done.named(there[0])} is on your list already." if there else None


def nothing_ticked(deed: told_done.Deed | None, verb: str) -> str | None:
    """What is said to "I haven't called the vet, put it back" when no job of that name was ever marked done."""
    if deed is None or not open_jobs.is_errand(verb):
        return None
    nothing = "Nothing about that was marked done, so there is nothing to put back."
    thing = promises_deeds.longest(deed.said.casefold())[1]
    if not re.search(rf"\b{re.escape(thing)}$", deed.said, re.I) or re.search(r"n['\u2019]t\b|\bnot\b", deed.said, re.I):
        return nothing
    thing = personal_pairs.second_person("x " + deed.said[len(deed.said) - len(thing):].strip(" .!"))[2:]
    return f"{nothing}\n\nShall I remind you to {verb} {thing} tomorrow at 9?"


def reply(session: Session, question: str, now, title, errands: bool = False) -> str | None:  # noqa: ANN001
    """What Chat says to it; with `errands` only to a job of the kind a to-do list holds ("buy", "book", "call")."""
    need = read(question, now)
    if need is None or errands and not open_jobs.is_errand(open_jobs.verb_and_words(need[0])[0]):
        return None
    job, dated = need
    if there := _listed(session, told_done.made(*promises_deeds.longest(job), job), title):
        return there
    yours = personal_pairs.second_person(job)
    return f"That sounds like something to do.\n\nShall I remind you to {job[:1]}{yours[1:]}{'' if dated else ' tomorrow at 9'}?"
