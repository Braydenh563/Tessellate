"""What an act over a set would do, asked and not told (L-chat-7401): "if I deleted the January notes what would I lose",
"should I archive my old notes", "don't delete anything, but which notes would you bin". The notes are named and nothing is
planned: whether to do it stays the person's call, and the sentence that would plan it is offered."""

from __future__ import annotations

import re
from datetime import datetime

from sqlalchemy.orm import Session

from tessellate.ai import query_kinds, query_trends_more, set_words, table_sets
from tessellate.core.lazyre import lazy_compile

_VERB = r"(?P<verb>delete|bin|trash|remove|get rid of|throw away|archive|pin|unpin)"
_PAST = {"deleted": "delete", "binned": "bin", "trashed": "bin", "removed": "remove", "got rid of": "get rid of", "archived": "archive", "threw away": "throw away", "pinned": "pin", "unpinned": "unpin"}
_IF = lazy_compile(rf"^(?:so |and |ok )?(?:if|suppose|say) i (?:were to |was to )?(?P<verb>{'|'.join(_PAST)}|delete|bin|archive|remove|pin|unpin) (?P<x>.+?),? (?:what|which|how (?:many|much)) (?:would|will|do|notes would|notes will|things would)\b.*$", re.IGNORECASE)
_SHOULD = lazy_compile(rf"^(?:do you think )?(?:should|shall) i {_VERB} (?P<x>.+)$|^(?:is it (?:worth|ok|safe) (?:to )?|would it be (?:ok|safe|worth it) to ){_VERB.replace('verb', 'verb2')} (?P<x2>.+)$", re.IGNORECASE)
_WOULD_YOU = lazy_compile(r"^(?:do ?n'?t|do not|without) (?:delet(?:e|ing)|bin|chang(?:e|ing)|do(?:ing)?)(?: anything)?(?: yet)?,? (?:but )?(?:which|what)(?: of my)? notes would you|^(?:which|what)(?: of my)? notes (?:would you|should i|could i|can i)(?: \w+)? (?:delete|bin|get rid of|throw away|clear out|archive|lose)\b", re.IGNORECASE)
_WAY = {"archive": "Archiving keeps them: they leave your lists and can still be found and brought back.", "pin": "Pinned notes stay at the top of your list.", "unpin": "They stay where they are, and leave the top of your list."}
_BINNED = "They would go to the bin first, where they can be restored."
_SHOWN = 6


def _named(rows: list[dict]) -> str:
    lines = [f"- [{str(r['_title']).replace('[', '(').replace(']', ')')}]({r['_open']})" for r in rows[:_SHOWN]]
    return "\n".join(lines) + (f"\n\nand {len(rows) - _SHOWN} more." if len(rows) > _SHOWN else "")


def _count(rows: list[dict]) -> str:
    return f"{len(rows)} {'note' if len(rows) == 1 else 'notes'}"


def _candidates(book: query_kinds.Book, now: datetime) -> tuple[str, list[str]]:
    """The notes there is least in: with a title and nothing else, then a year untouched."""
    rows = book.rows("note")
    bare = [r for r in rows if not (r.get("words") or r.get("boxes") or r.get("files") or r.get("pinned"))]
    old = [r for r in rows if r not in bare and not r.get("pinned") and (now.replace(tzinfo=None) - query_trends_more.touched(r)).days >= 365]
    parts = [f"**{say}** ({len(some)}):\n\n{_named(some)}" for say, some in (("Nothing but a title", bare), ("Not made, changed or opened in a year", old)) if some]
    if not parts:
        return "None stands out: every note has something in it and has been used in the last year. Nothing is deleted.", []
    return "These have the least to lose. Nothing is deleted, and which to keep is your call.\n\n" + "\n\n".join(parts), ["Delete my empty notes"] if bare else []


def asks(text: str) -> bool:
    return bool(_WOULD_YOU.match(text) or _IF.match(text) or _SHOULD.match(text) and re.search(r"\b(?:notes|entries)\b", text, re.I))


def said(question: str, session: Session, now: datetime) -> tuple[str, list[str]] | None:
    """The answer and what to ask next, or None when the question is no such one, or names no set the tables read."""
    text = " ".join(str(question or "").replace("’", "'").split()).strip(" .!?")
    if len(text) > 160:
        return None
    if _WOULD_YOU.match(text):
        return _candidates(query_kinds.book(session, now), now)
    found = _IF.match(text) or _SHOULD.match(text)
    if not found:
        return None
    held = found.groupdict()
    verb, phrase = (held.get("verb") or held.get("verb2")).lower(), (held.get("x") or held.get("x2")).strip()
    verb = _PAST.get(verb, verb)
    if not set_words.is_a_set(phrase):
        #: "Old notes" with no "my" is the same set.
        phrase = f"my {phrase}"
    return _told(session, verb, phrase, now)


def _on_the_card(session: Session, order: str, now: datetime) -> set[int] | None:
    """The notes the order's own card would name, so advice and card never count differently; None with no card.
    A plan writes nothing."""
    from tessellate.ai import commands

    parsed = commands.read(order, now)
    card = commands.plan(session, parsed).get("card") if parsed else None
    args = [step.get("arguments") or {} for step in (card or {}).get("steps") or []]
    ids = {i for a in args for i in (a.get("note_ids") or a.get("ids") or [a.get("note_id")]) if i is not None}
    return ids or None


def _told(session: Session, verb: str, phrase: str, now: datetime) -> tuple[str, list[str]] | None:
    book = query_kinds.book(session, now)
    ids = _on_the_card(session, f"{verb} {phrase}", now) or table_sets.reads_as(phrase, book)
    if ids is None:
        return None
    rows = [r for r in book.rows("note") if r["id"] in ids]
    if not rows:
        return "Nothing: no note of yours fits that.", []
    way = _WAY.get(verb, _BINNED)
    said = f"That is your call. It would be {_count(rows)}, and nothing is changed until you Confirm. {way}\n\n{_named(rows)}"
    return said, [f"{verb[:1].upper()}{verb[1:]} {phrase}"]
