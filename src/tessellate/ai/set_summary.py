"""A summary of a set the notebook names, a tag or a category (L-chat-7404): every note in it, by the set's name.

The set is read by the one query layer (`query_answer.read`), so it is the same set a count says, with nothing archived,
binned or private; the lines are the several-notes summary's (`composer_study._summaries`)."""

from __future__ import annotations

import re
from collections.abc import Callable
from datetime import datetime

from sqlalchemy.orm import Session

from tessellate.ai import composer_study, query_answer, query_run, query_say, realise

_ASKS = re.compile(
    r"^\W*(?:(?:can|could|would) you |please )*(?:(?:(?:give|show|write|get)(?: me)? )?(?:an? |the )?(?:quick |short |brief )?(?:summary|rundown|run-down|recap|overview|tl;?dr|digest)(?: of| on| for)?"
    r"|summari[sz]e|sum up|recap|tl;?dr(?: of| on)?|brief me on|catch me up on|fill me in on):?\s+(?P<what>\S.*?)(?:,? please)?$", re.I)
_TAG = re.compile(r"^(?:(?:everything|all|anything)(?: that is| that's)?(?: notes)? tagged #?|#)(?P<name>[\w-]+)$|^(?:the )?(?P<kept>[\w-]+) tag$", re.I)
_PLACE = re.compile(r"^(?:(?:everything|all)(?: that is)? (?:in|under|filed under)(?: my| the)? (?P<in>.+?)|(?:the |my )?(?P<kind>.+?) category)$", re.I)
_PICTURE = re.compile(r"!\[[^\]\n]{0,300}\]\(")
_HELD = re.compile(r"^\W*(?:what(?:'s| is| do i have)?) (?:in|under) (?P<what>(?:the |my )?[\w -]+? (?:tag|category))[\s?.!]*$", re.I)
#: The one condition of a question on a subject: "my baking notes", "notes tagged baking".
SUBJECT = frozenset({"tags", "category", "space"})


def _ask(question: str) -> re.Match[str] | None:
    """`_ASKS` on the question less its closing marks, taken off here so no pattern runs back over them."""
    end = len(question)
    while end and (question[end - 1] in "?.!" or question[end - 1].isspace()):
        end -= 1
    return _ASKS.match(question[:end])


def _phrase(what: str) -> str:
    """The set said as the query layer reads one: "#running" and "the running tag" are notes tagged running."""
    what = re.sub(r"\bnotes in (?:the )?([\w-]+) tag$", r"notes tagged \1", what.strip(), flags=re.I)
    if tag := _TAG.match(what):
        return f"notes tagged {tag['name'] or tag['kept']}"
    if place := _PLACE.match(what):
        return f"notes in {place['in'] or place['kind']}"
    return what


def _named(conds) -> str:  # noqa: ANN001
    kept = {c.key: str(c.value) for c in conds}
    if set(kept) == {"tags"}:
        return f"tagged {kept['tags']}"
    return f"in {kept.get('category') or kept.get('space')}"


def _one_set(plan) -> bool:  # noqa: ANN001
    """Notes of one tag, category or space and nothing else: no count, no grouping."""
    if not isinstance(plan, query_answer.Plan) or plan.kind != "note" or plan.agg or plan.group or len(plan.conds) != 1:
        return False
    return plan.conds[0].key in SUBJECT and plan.conds[0].op == "is"


def said(question: str, session: Session, now: datetime, notes: Callable[[], list[dict]]) -> composer_study.Reply | None:
    """The summary and what to ask next, or None when the question is no summary of one tag, category or space, or a
    note in it holds a picture: the composer says what a picture shows. The note the set is defined in leads."""
    asked = _ask(question or "")
    if asked is None:
        return None
    plan, book = query_answer.read(_phrase(asked["what"]), session, now)
    if not _one_set(plan):
        return None
    ids = [row["id"] for row in query_run.run(plan, book).rows]
    held = {n["id"]: n for n in notes()}
    found = [held[i] for i in ids if i in held]
    if not found or any(_PICTURE.search(str(n.get("content") or "")) for n in found):
        return None
    named = _named(plan.conds)
    head = f"You have {realise.count_word(len(found))} {'note' if len(found) == 1 else 'notes'} {named}:"
    return composer_study._summaries(composer_study.Ctx(question, found, now), found, str(plan.conds[0].value), head=head, cap=query_say.LISTED)  # noqa: SLF001


def listing(question: str, session: Session, now: datetime) -> str:
    """"Overview of notes tagged running" and "what is in the running tag" as the set they name, "notes tagged running",
    where notes are listed and not summed up (Statistics). Any other question as it was."""
    asked = _ask(question or "") or _HELD.match(question or "")
    if asked is None:
        return question
    phrase = _phrase(asked["what"])
    return phrase if _one_set(query_answer.read(phrase, session, now)[0]) else question
