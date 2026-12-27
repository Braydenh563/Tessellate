"""An act on what the last answer was about (L-chat-7401): "which notes have no category", then "move them all to home";
"pin my work notes", then "not the team ones, unpin those"; "which reminders are late", then "push those to low priority".

The server keeps no conversation, so the set is read again from the last question: its plan (`query_answer.plan_of`), or
the phrase of the last act. The words standing for it ("them", "those", "the rest") are replaced by a phrase that is only
used when it reads back as the very same rows, and the sentence then is an act like any other: its card names them all."""

from __future__ import annotations

import re
from datetime import datetime

from sqlalchemy.orm import Session

from tessellate.ai import consent, query_answer, query_kinds, query_run, reminder_sets, set_words, table_sets
from tessellate.ai.query_read import Plan
from tessellate.core.lazyre import lazy_compile

_THEM = r"(?:all (?:of )?(?:them|those|these)|(?:them|those|these)(?: all| ones| notes| reminders)?|the lot|every one of them|each of them)"
_REST = r"(?:the (?:rest|others|other ones|remaining ones)(?: of them)?|all the (?:rest|others))"
_LEAD = lazy_compile(r"^(?:(?:wait|no|nope|oh|ok|okay|actually|actualy|hmm|hm|well|and|so|then|now|please|just|but|yes|yeah|sorry|right|great|cool|thanks)\b[ ,.]*)+", re.IGNORECASE)
_STANDS = lazy_compile(rf"\b(?:(?P<rest>{_REST})|{_THEM})(?=$|[\s,.!?])", re.IGNORECASE)
#: "Not the team ones, unpin those", "not january though, just archive the rest".
_NOT_THESE = lazy_compile(r"^not (?P<x>\S.*?)(?: though| tho)?(?:,\s*|\s+(?:just|but|so) )(?:(?:just|but|so|and|please) )*(?P<act>\S.*)$", re.IGNORECASE)
_TAG_IT = lazy_compile(r"^(?:tag|label) $", re.IGNORECASE)
_LONGEST = 160


def _notes_phrase(plan: Plan, book: query_kinds.Book) -> str | None:
    """The words that read back as the notes of `plan`."""
    rows = {row["id"] for row in query_run.run(plan, book).rows}
    noun = query_kinds.noun_of(plan.conds, "notes")
    lead = f"{plan.limit} " if (plan.limit or 0) > 1 else ""
    sort = {("words", True): "longest ", ("words", False): "shortest ", ("created_at", True): "newest ", ("created_at", False): "oldest "}.get((plan.sort, plan.down), "") if plan.limit else ""
    for phrase in (f"all my {noun}", f"the {lead}{sort}{noun}", f"all the notes {' and '.join(c.said for c in plan.conds)}"):
        if table_sets.reads_as(phrase, book) == rows:
            return phrase
    return None


def _reminders_phrase(session: Session, plan: Plan, book: query_kinds.Book, now: datetime) -> str | None:
    rows = {row["id"] for row in query_run.run(plan, book).rows if not row.get("done_at")}
    phrase = "all my " + query_kinds.noun_of(plan.conds, "reminders")
    found = reminder_sets.described(session, phrase, now)
    return phrase if found and rows and {i["id"] for i in found[0]} == rows else None


def _asks(said: str) -> bool:
    """Whether a turn asked for something: a yes, a no and an undo are about the turn before."""
    return consent.says(said) is None and not _UNDO.match(said)


def last_set(session: Session, history: list[dict], now: datetime) -> str | None:
    """What the last thing asked was about, as a phrase an act takes, or None when it was no set."""
    from tessellate.ai import commands

    asked = [said for turn in history if (said := " ".join(str(turn.get("question") or "").split())) and _asks(said)]
    if not asked:
        return None
    act = commands.read_typed(asked[-1], now) or {}
    if act.get("set") == "described" or act.get("intent") == "reminder_priority" and act.get("many"):
        return act["phrase"]
    return _of_the_question(session, asked, now)


def _of_the_question(session: Session, asked: list[str], now: datetime) -> str | None:
    book = query_kinds.book(session, now)
    plan = query_answer.plan_of(asked, book)
    if plan is None or plan.agg not in ("", "count") or plan.group or plan.sides or plan.part:
        return None
    if plan.kind == "note":
        return _notes_phrase(plan, book)
    return _reminders_phrase(session, plan, book, now) if plan.kind == "reminder" else None


_UNDO = lazy_compile(r"^(?:actually |no |wait )*(?:undo|put (?:it|them|that) back|revert)\b.{0,20}$", re.IGNORECASE)


def _reworded(said: str, phrase: str) -> str | None:
    """The sentence with the set named in it, or None when nothing in it stands for one."""
    but = ""
    if left := _NOT_THESE.match(said):
        said, but = left.group("act"), left.group("x")
    found = _STANDS.search(said)
    if found is None:
        return None
    if but:
        but = f" {'except' if found.group('rest') else 'but only'} {but}"
    elif found.group("rest"):
        return None  # "the rest" of what was never said
    if set_words.has_exception(phrase) and but:
        return None
    head, tail = said[: found.start()], said[found.end():]
    if _TAG_IT.match(head) and re.fullmatch(r" [^\W\d][\w-]*", tail):
        tail = f" as{tail}"  # "tag them inbox"
    return f"{head}{phrase}{but}{tail}"


def read(session: Session, question: str, history: list[dict] | None, now: datetime) -> str | None:
    """The act `question` is, with the last answer's set named in it; None when it is no act on one."""
    from tessellate.ai import commands

    said = " ".join((question or "").replace("’", "'").split()).strip(" .!?")
    said = _LEAD.sub("", said)
    if not history or not said or len(said) > _LONGEST or not _STANDS.search(said):
        return None
    #: Read once with a set any act takes, so a question ("what do those say") costs no look at the notebook.
    stand_in = [_reworded(said, some) for some in ("my notes from last week", "my reminders due this week")]
    if not any(_is_a_set_act(commands.read_typed(one, now)) for one in stand_in if one):
        return None
    phrase = last_set(session, history, now)
    sentence = _reworded(said, phrase) if phrase else None
    return sentence if sentence and _is_a_set_act(commands.read_typed(sentence, now)) else None


def _is_a_set_act(act: dict | None) -> bool:
    return bool(act) and (act.get("set") in ("described", "window", "subject") or act.get("intent") == "reminder_priority" and bool(act.get("many")))
