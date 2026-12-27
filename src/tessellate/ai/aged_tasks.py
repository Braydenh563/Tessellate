"""The oldest and newest of what is still to do (L-chat-7412): "the oldest tasks", "which to-do has been open the
longest", "latest checklist items", "and the newest one". By the day each was written, which no table of rows holds
for a box in a note. The items are the ones Statistics counts (`stats_book`), so Chat and that box name the same."""

from __future__ import annotations

import re
from dataclasses import dataclass, replace
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from tessellate.ai import composer_frame, composer_plan, composer_small, realise, stats_book, study
from tessellate.ai.stats_book import Item
from tessellate.core import clock, request_words
from tessellate.core.database import Document, Entry, Goal, GoalItem
from tessellate.entry import manager

SHOWN = 5
MOST = 20
#: How many of the newest notes are read for the doing of a task written earlier.
NOTES_READ = 400

_NEW = r"newest|latest|most recent(?:ly (?:added|written))?|last added"
_AGE = rf"(?P<age>oldest|earliest|first|longest[- ](?:standing|open|running|outstanding|waiting)|{_NEW})"
_N = r"(?:(?P<n>\d{1,2}|one|two|three|four|five|six|seven|eight|nine|ten) )?"
_STATE = r"(?:(?P<state>open|unticked|unchecked|unfinished|outstanding|pending|incomplete|undone|done|ticked(?: off)?|checked(?: off)?|finished|completed) )?"
_LISTS = r"(?:check ?lists?|to[- ]?do lists?|task lists?|lists?)"
_BOXES = r"check ?list (?:items?|things?)|check ?box(?:es)?|(?:unticked|unchecked|ticked|checked|open) (?:items?|boxes?)"
_THING = rf"(?P<thing>{_BOXES}|tasks?|to[- ]?dos?|jobs?|chores?|(?:items?|things?) on (?:my|the) {_LISTS})"
_TAIL = rf"(?: (?:i have|i've got|i wrote|i added|i made|have i got|do i have|on (?:my|the) {_LISTS}|there (?:is|are)))*"
_LEAD = rf"^{request_words.PLAN_LEAD}(?:(?:show|list|give|tell|find|get)(?: me)? |what(?:'s| is| are)? |which (?:is|are) )?(?:(?:all )?(?:of )?(?:my|the) )?"

_PLAIN = re.compile(rf"{_LEAD}{_N}{_AGE} {_N.replace('<n>', '<m>')}{_STATE}{_THING}{_TAIL}$")
_THING_ON_LIST = re.compile(rf"{_LEAD}(?P<age>oldest|earliest|first|newest|latest) (?P<thing>(?:thing|item|one)) on (?:my|the) {_LISTS}$")
_SORTED = re.compile(
    rf"{_LEAD}(?:{_THING},? (?:(?P<age>oldest|newest|latest) first|(?:by|in order of) (?:age|date(?: added| written)?))"
    r"|(?:sort|order) (?:my |the )?(?P<thing2>tasks|to[- ]?dos|checklist items) by (?:age|date(?: added| written)?))$"
)
_LONGEST = re.compile(
    rf"^{request_words.PLAN_LEAD}(?:(?:which|what) (?P<thing>task|to[- ]?do|item|chore|job|thing|checklist item)(?:'s| is| has| have i)?(?: been| had)?"
    r"(?: (?:open|waiting|outstanding|unfinished|there|left|pending|on (?:my |the )?(?:to[- ]?do )?list))? (?:the )?(?:longest|oldest)"
    r"|what (?:have i|did i) (?:been )?(?:putting off|put off|left undone|leaving|ignoring|avoiding)(?: for)? (?:the )?longest"
    r"|what(?:'s| has)(?: been)? (?:on (?:my |the )(?:to[- ]?do )?list|waiting|outstanding|open|undone) (?:the )?longest"
    r"|what(?:'s| is) my longest[- ](?:standing|open|running|outstanding) (?P<thing2>task|to[- ]?do|item|chore|job))$"
)
#: After one of these: "and the newest one", "what about the done ones", "show me 3".
_FOLLOW = re.compile(
    r"^(?P<lead>(?:(?:and|ok|so|now|just|only|what about|how about|show me|give me|show)[, ]+)*)(?:the )?(?:(?P<n>\d{1,2}|two|three|four|five|ten) ?)?"
    r"(?:(?P<age>oldest|newest|latest)(?: ones?)?|(?P<state>done|ticked|finished|completed|open|unticked) ones?|(?P<more>more)|of them)?$"
)
_WORDS = dict(zip("one two three four five six seven eight nine ten".split(), range(1, 11), strict=True))


@dataclass(frozen=True)
class Asked:
    newest: bool = False
    n: int = SHOWN
    done: bool = False
    #: Checklist items alone, or reminders beside them ("tasks", as "my tasks" lists both).
    boxes: bool = False


def _number(said: str | None) -> int | None:
    return None if not said else _WORDS.get(said) or int(said)


def _flat(question: str) -> str:
    low = " ".join((question or "").lower().replace("’", "'").split()).rstrip("?.! ")
    return re.sub(r"(?: please| pls)$", "", low).replace("what's the", "what is the")


def _boxes_only(thing: str) -> bool:
    return bool(re.search(r"check|box|item|on (?:my|the)|thing", thing))


def _standalone(low: str) -> Asked | None:
    if found := _PLAIN.match(low) or _THING_ON_LIST.match(low):
        said, thing = found.groupdict(), found["thing"]
        one = not thing.endswith(("s", "boxes")) and not thing.startswith(("item", "thing")) or thing in ("item", "thing", "one")
        state = said.get("state") or ""
        ticked = bool(re.match(r"done|ticked|checked|finished|completed", state or thing))
        return Asked(bool(re.match(_NEW, found["age"])), _number(said.get("n") or said.get("m")) or (1 if one else SHOWN), ticked, _boxes_only(thing))
    if found := _SORTED.match(low):
        thing = found["thing"] or found["thing2"]
        return Asked(found["age"] in ("newest", "latest"), MOST, False, _boxes_only(thing))
    if found := _LONGEST.match(low):
        thing = found["thing"] or found["thing2"] or ""
        return Asked(n=1, boxes="item" in thing)
    return None


def asked(question: str, before: Asked | None = None) -> Asked | None:
    """What is asked, going on from what was asked `before` it where this one is only a change to that."""
    low = _flat(question)
    if found := _standalone(low):
        return found
    follow = _FOLLOW.match(low) if before else None
    #: A lead and something after it, or the age alone ("the newest"): "ok" and "3" are no change to a list.
    if follow is None or not (follow["age"] or follow["lead"] and any(follow[k] for k in ("n", "state", "more"))):
        return None
    age, state = follow["age"], follow["state"]
    n = min(before.n + SHOWN, MOST) if follow["more"] else _number(follow["n"])
    return replace(before, newest=before.newest if not age else age != "oldest", done=before.done if not state else state not in ("open", "unticked"), n=n or before.n)


def of_the_talk(question: str, earlier: list[str]) -> Asked | None:
    """`question` read after the questions before it, each able to change the one before."""
    before = None
    for said in earlier:
        before = asked(said, before)
    return asked(question, before)


def _items(book: stats_book.Book, want: Asked) -> list[Item]:
    items = list(book.all("tasks_done" if want.done else "tasks_open"))
    if not want.boxes:
        done = {item.id for item in book.all("reminders_done")}
        held = {item.title.strip().casefold() for item in items}
        items += [item for item in book.all("reminders") if (item.id in done) == want.done and item.title.strip().casefold() not in held]
    return sorted((item for item in items if item.at), key=lambda item: item.at, reverse=want.newest)


def _where(session: Session, item: Item, linked: bool) -> str:
    """The note, document or goal a box is in, by name; "" for a reminder."""
    if item.kind == "note":
        note = session.get(Entry, item.id)
        name, to = composer_frame.name_of({"id": item.id, "content": note.content if note else ""}), f"#/notes/{item.id}"
    elif item.kind == "document":
        paper = session.get(Document, item.id)
        name, to = (paper.title if paper else "") or "Untitled", f"#/docs/{item.id}"
    elif item.kind == "step":
        step = session.get(GoalItem, item.id)
        goal = session.get(Goal, step.goal_id) if step else None
        name, to = (goal.title if goal else "") or "Goal", "#/notes/goals"
    else:
        return ""
    name = name.replace("[", "(").replace("]", ")")
    return f"[{name}]({to})" if linked else name


def _day(at: datetime, today) -> str:  # noqa: ANN001
    return realise.say_day(at.date(), today, weekday=False)


def _due(item: Item, now: datetime, done: bool) -> str:
    if done or not item.due:
        return ""
    return f", due {_day(item.due, now.date())}" + (" and overdue" if item.due < now else "")


def _noun(want: Asked, n: int) -> str:
    state = "ticked" if want.done else "open"
    one = "checklist item" if want.boxes else "task"
    state = "ticked" if want.done and want.boxes else "done" if want.done else state
    return f"{state} {one}{'' if n == 1 else 's'}"


def _one(session: Session, want: Asked, item: Item, total: int, now: datetime, linked: bool) -> str:
    lead = f"Your {'only' if total == 1 else 'newest' if want.newest else 'oldest'} {_noun(want, 1)} is “{item.title.rstrip('.')}”"
    days = (now.date() - item.at.date()).days
    since = f"{_day(item.at, now.date())}" + (f", {composer_small.ago(days)}" if days > 1 else "")
    if item.kind == "reminder":
        verb = "ticked off" if want.done else "set"
        return f"{lead}, a reminder {verb} {since}{_due(item, now, want.done)}."
    return f"{lead}, in {_where(session, item, linked)}, written {since}."


def _line(session: Session, item: Item, now: datetime, done: bool, linked: bool) -> str:
    day = realise.say_day(item.at.date(), now.date(), weekday=False, short=True)
    where = _where(session, item, linked)
    if where:
        return f"- {item.title} ({where}, {day})"
    return f"- {item.title} (reminder {'ticked off' if done else 'set'} {day}{_due(item, now, done)})"


def _not_done_since(session: Session, book: stats_book.Book, items: list[Item]) -> list[Item]:
    """The items less those a later note records as done, as "what is left" leaves them out. The notes read are the
    newest and those the boxes are in: the oldest task is often in a note past the ones a turn reads."""
    held = {item.id for item in items if item.kind == "note"}
    if not held:
        return items
    rows = session.execute(manager.note_filter(select(Entry.id, Entry.content, Entry.created_at)).where(Entry.is_private.is_(False), Entry.archived_at.is_(None)).order_by(Entry.created_at.desc())).all()
    notes = [{"id": i, "content": text or "", "created_at": book.local(made).replace(tzinfo=None)} for at, (i, text, made) in enumerate(rows) if at < NOTES_READ or i in held]
    boxes = [(study.clean(item.title), {"id": item.id}) for item in items if item.kind == "note"]
    left = {(note["id"], task) for task, note in composer_plan.not_done_later(notes, boxes)}
    return [item for item in items if item.kind != "note" or (item.id, study.clean(item.title)) in left]


def answer(want: Asked, session: Session, now: datetime, linked: bool = True) -> str:
    """What was asked, said."""
    now = clock.on_users_zone(now)
    book = stats_book.book(session, now)
    items = _items(book, want)
    if not want.done:
        items = _not_done_since(session, book, items)
    total = len(items)
    if not total:
        kinds = "checklist item" if want.boxes else "task"
        return f"No {kinds} is ticked off yet." if want.done else f"You have no open {kinds}s."
    shown = items[: min(want.n, MOST)]
    if want.n == 1 or total == 1:
        return _one(session, want, shown[0], total, now, linked)
    order = "newest" if want.newest else "oldest"
    count = realise.count_word(len(shown))
    lead = f"Your {count} {order} {_noun(want, len(shown))}:" if len(shown) < total else f"Your {_noun(want, total)}, {order} first:"
    lines = [lead, ""] + [_line(session, item, now, want.done, linked) for item in shown]
    if rest := total - len(shown):
        lines += ["", f"And {rest} {'older' if want.newest else 'newer'}."]
    return "\n".join(lines)
