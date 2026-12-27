"""An item asked about by its name, where no note answers: the reminder, the file, the contact it is, said as that.

With only a reminder on a boiler, "tell me about the boiler" said nothing was found and "boiler" alone was asked
back as a word nobody knew (L-general-3050, L-chat-2881)."""

from __future__ import annotations

import re

from sqlalchemy.orm import Session

from tessellate.ai import activity, clock_words, realise
from tessellate.api import chat_items
from tessellate.api.chat_request import _StreamRequest
from tessellate.core import deps
from tessellate.core.calendar_words import day_said
from tessellate.core.config import user_now

#: Everything there is on a thing; a question of one fact ("when is the boiler service") has its own readers.
_ABOUT = re.compile(
    r"^(?:(?:and|so|ok|okay|hey|please) )*(?:tell me (?:more )?about|(?:what|how) about|what do i know about|what (?:have i|do i have|is there|i have)(?: got)? (?:on|about)|"
    r"(?:do i have|have i got|is there) (?:anything|something|notes?|a note) (?:on|about)|anything (?:on|about)|(?:find|search (?:my notes )?for|look (?:up|for)|show me|summari[sz]e))\s+(?:(?:the|my|our|a|an)\s+)?(?P<thing>.+)$", re.I)
_ARTICLE = re.compile(r"^(?:the|my|our|a|an)\s+", re.I)


def _thing(question: str, unplaced) -> str:  # noqa: ANN001
    """What is asked about, whole: after "tell me about the", or the message itself when it is a bare name."""
    said = " ".join((question or "").split()).strip(" ?.!")
    if about := _ABOUT.match(said):
        return about["thing"]
    return _ARTICLE.sub("", said) if len(said.split()) <= 5 and unplaced(said) else ""


def _reminders(session: Session, ids: list[int], now) -> list[str]:  # noqa: ANN001
    from tessellate.ai.reminder_private import spoken
    from tessellate.repo import reminders

    out = []
    for row in sorted(spoken(session, reminders.by_ids(session, ids).values()), key=lambda r: r.due_at):
        due = f"{realise.localised_days(day_said(row.due_at, now))} at {clock_words.clock_time(row.due_at)}"
        out.append(f"{realise.in_quotes(row.text)}, {'done, was due' if row.done else 'due'} {due}")
    return out


def _others(items: list) -> list[str]:
    """"Marek Nowak" (contact), linked, with what it says in its first line when that is more than its name."""
    out = []
    for (kind, source, ref), found in items:
        title = " ".join(str(found.get("title") or "").split()) or "Untitled"
        body = next((line.strip() for line in str(found.get("body") or "").splitlines() if line.strip() and line.strip() != title), "")
        label = chat_items.LABELS.get(kind, kind).lower()
        link = activity.thing_link(activity.thing_address(kind, source), int(ref), realise.cut_title(title, 60))
        out.append(f"{realise.with_article(label)} called {realise.in_quotes(link)}" + (f": {realise.cut_title(body, 120).rstrip('.')}" if body else ""))
    return out


def _laid_out(head: str, lines: list[str]) -> str:
    return f"{head} {lines[0]}." if len(lines) == 1 else f"{head}:\n\n" + "\n".join(f"- {line[:1].upper()}{line[1:]}" for line in lines)


def _items(session: Session, terms: list[str], thing: str, whole: bool) -> list:
    """Said by its own words, never by meaning or by its kind alone, and no saved chat: those are listed, not named."""
    items = [(key, f) for key, f in chat_items.matched(session, terms, thing) if key[0] != "chat" and not any(map(f.get, ("by_meaning", "by_kind")))]
    return [(key, f) for key, f in items if " ".join(str(f.get("title") or "").lower().split()) == thing.lower()] if whole else items


def _answered(question: str, quoted: set) -> bool:
    """A note answers, or the item's own words do where the question asks for them ("tell me about the boiler")."""
    return bool(quoted) and bool(quoted - set(chat_items.LABELS) or _ABOUT.match(" ".join(question.split())))


def said(session: Session, question: str, words, unplaced, now, whole: bool = False) -> tuple[str, str, list[str]] | None:  # noqa: ANN001
    """(the answer, the thing asked about, what to ask next) for what holds the name but is no note; None when nothing does.
    `whole`: only what is called exactly that (a saved link's bare name was answered with its address, L-chat-2881)."""
    thing = _thing(question, unplaced)
    terms = words(thing) if thing else []
    if not terms:
        return None
    items = _items(session, terms, thing, whole)
    due = _reminders(session, [int(key[2]) for key, _ in items if key[0] == "reminder"], now)
    lines = [*(f"a reminder: {line}" for line in due), *_others([i for i in items if i[0][0] != "reminder"])]
    if not lines:
        return None
    head = f"No note on {realise.in_quotes(thing)}, but you have"
    if 1 < len(due) == len(lines):
        lines, head = due, f"{head} {realise.count_word(len(due))} reminders"
    return _laid_out(head, lines), thing, ["What are my reminders?"] if due else []


def events(req: _StreamRequest, result: dict | None, words, unplaced) -> list[dict] | None:  # noqa: ANN001
    """The turn's events when the answer is a miss (`result` None), quotes nothing but a reminder's own words, or the message is an item's whole name."""
    rows = (result or {}).get("grounding") or []
    if req.images_raw or req.skill or req.body.note_ids or (result or {}).get("shape") == "help":
        return None
    quoted = {row.get("kind") for row in rows} - {"reminder"}
    if _answered(req.question or "", quoted):
        return None
    found = said(req.session, req.question or "", words, unplaced, user_now(deps.get_config()), whole=bool(quoted))
    if found is None:
        return None
    text, thing, asks = found
    out: list[dict] = [{"type": "answer", "delta": text}, {"type": "frame", "frame": {"note_ids": [], "subject": thing, "refs": []}}]
    return [*out, {"type": "offer", "offer": {"kind": "ask", "label": "", "asks": asks}}] if asks else out
