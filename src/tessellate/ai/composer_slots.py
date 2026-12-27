"""Slot-first answers (audit 1029 C22, C23, C33; INBOX 1357).

A question has a slot, and the item that answers it must hold it: a ticked or
unticked task for "did I pay X", an open task for "what is left on X", a
dated line that says the thing for "how long since I called mum". When no item
holds the slot the answer says so; it never offers a near item (the first
list, the first to-do) as if it were the answer. No model, and the same with
one on. Every pattern here is anchored with one `.+` at the end and the rest
is read in code, so it stays linear (`tests/test_composer_regex_linear_1029.py`).
"""

from __future__ import annotations

import functools
import re
from collections.abc import Callable
from datetime import date
from typing import NamedTuple

from tessellate.core import task_line
from tessellate.core.lazyre import lazy_compile
from tessellate.ai import composer, composer_digest_words, composer_doings, composer_lists, composer_notime, composer_subject, realise, recognise
from tessellate.ai import composer_ask, composer_how_often, composer_table_rows, recognise_reminders
from tessellate.ai import composer_body, composer_digest_cues, composer_fit_asks, composer_side_by_side
from tessellate.ai import composer_named_days, composer_covers, composer_slot_words
from tessellate.ai.composer_span import pair_subject as _pair_subject
from tessellate.ai import when as when_words
from tessellate.ai.composer_done import (  # noqa: F401  (moved; re-exported)
    _DOING_END, _FILLER, _UNDONE, _asked_thing, _done_later, _holds, _says_verb, _stems, _verb_forms, planned,
    recorded_later,
)
from tessellate.core.calendar_words import MONTHS, WEEKDAYS_LOWER

_DID = re.compile(r"^(?:did|have|has)\s+(?:i|we)\s+(?:already\s+|yet\s+|ever\s+)?(.+)$", re.I)
#: "Do I need to renew my passport": a yes when a note says to (R9-7).
_NEED_TO = re.compile(r"^(?:do|should)\s+i\s+(?:still\s+)?(?:need|have)\s+to\s+(.+)$", re.I)
_LEFT = re.compile(r"^what(?:'s|\s+is|\s+else\s+is|\s+is\s+still)?\s+(?:still\s+)?(?:left|remaining|outstanding|open)\s*(.*)$", re.I)
#: "What's still on my grocery list", "what haven't I bought from it yet":
#: the open items, not the whole list (2026-10-30 probe).
_STILL_ON = re.compile(
    r"^what(?:'s|\s+is|\s+are)?\s+(?:still\s+(?:unchecked\s+|unticked\s+|open\s+|left\s+|to\s+(?:buy|do|get)\s+)?((?:on|in)\s+.+)|(?:have\s*n[o']t\s+i|haven't\s+i|have\s+i\s+not)\s+(?:bought|got|ticked(?:\s+off)?|packed|done)(?:\s+yet)?\s+((?:on|from|in)\s+.+?)(?:\s+yet)?)$",
    re.I,
)
#: "Is buying mint still on my list", "is comparing headphones still
#: outstanding": a yes or no about one open item (stress run 2026-10-30
#: quoted a journal line, or dumped the whole list).
_IS_STILL = re.compile(
    r"^is\s+(\S+(?:\s\S+)*?)\s+still\s+(?:on\s+(?:my|the)\b.*|outstanding|open|pending|to\s+do|unticked|unchecked|left)$",
    re.I,
)
_IS_DONE = re.compile(r"^(?:is|has)\s+(\S+(?:\s\S+)*?)\s+(?:been\s+)?(?:ticked(?:\s+off)?|done|finished|completed)(?:\s+yet)?$", re.I)
_NEED = re.compile(r"^what\s+(?:else\s+)?(?:do|should)\s+i\s+(?:still\s+)?(?:need|have)\s+to\s+(.+)$", re.I)
_SINCE = re.compile(r"^how\s+long\s+(?:has\s+it\s+been\s+)?since\s+(?:i|we)\s+(?:last\s+)?(.+)$", re.I)
_MARKERS = (" for ", " before ", " to ", " on ", " at ")


#: "to-do list" and "to do list" name the to-do note (L103).
_TODO_LIST = re.compile(r"\bto[- ]dos?(?= list\b)")


def _list_subject(rest: str) -> list[str]:
    """The stems of what a "left" question names: "on the Lisbon packing
    list" -> lisbon, pack; "to do for Atlas" -> atlas (the verb before the
    marker is the asking, not the subject)."""
    rest = " " + _TODO_LIST.sub("todo", " ".join(rest.lower().split())) + " "
    cut = [rest.find(m) for m in _MARKERS if rest.find(m) >= 0]
    if cut and not rest.strip().startswith(("on ", "for ", "at ")):
        rest = rest[min(cut):]
    return _stems(rest) or [w for w in ("todo", "checklist") if w in rest.split()]


def _title_holds(view, stems: list[str]) -> bool:  # noqa: ANN001
    return bool(stems) and all(s in view.title_words for s in stems)


#: What is bought is on the shopping list: "what do I need to buy" names a
#: verb, and the list that verb is about (audit 1030 Z56).
_VERB_LISTS = {"buy": (["shop"], ["grocer"]), "bought": (["shop"], ["grocer"]), "get": (["shop"], ["grocer"])}


def _tasks(views: list, stems: list[str]) -> tuple[list, list]:
    """`(open, done)` task sentences of the best note the stems name: one
    whose title holds every stem first, then one filed or worded so
    (`composer_body._notes_named_by`, the reader the open-items questions share)."""
    for want in (stems, *_VERB_LISTS.get(stems[0], ())) if stems else ():
        named = composer_body._notes_named_by(views, set(want))  # noqa: SLF001
        for view in sorted(named, key=lambda v: (not _title_holds(v, want), v.rank)):
            tasks = [s for s in view.sentences if s.kind == "task"]
            if tasks:
                #: A box never ticked but done in a later note is done here
                #: too: one item, one state (fable-eye F3).
                later = [t for t in tasks if recorded_later(views, view, t)]
                return [(view, t) for t in tasks if not t.done and t not in later], [(view, t) for t in tasks if t.done or t in later]
    return [], []


#: A sentence that sets something to do: "Book the train to Leeds",
#: "Need to call the bank".
_TO_DO = lazy_compile(r"^\s*(?:[-*]\s*)?(?:(?:i\s+)?(?:need|have|want|plan) to\s+|remember to\s+|don't forget to\s+)?(?:go|buy|call|book|get|ask|pay|send|bring|check|email|text|draft|write|pack|order|fix|renew|sort|finish|print|post|return|clean)\b", re.I)


def _left_in_prose(out, stems: list[str], views: list) -> bool:  # noqa: ANN001
    """No checklist for it, but a note on it says what to do in sentences
    ("Book the train to Leeds and then draft the itinerary"): those, not "no
    checklist has anything left to tick" (2026-10-30 probe)."""
    for view in sorted(views, key=lambda v: v.rank):
        if not all(st in view.title_words or st in view.words for st in stems):
            continue
        to_do_lines = [s for s in view.sentences if s.kind == "prose" and _TO_DO.match(s.text)]
        if to_do_lines:
            header = f"There is no checklist for it, but {composer_lists._title(view)} has this to do:"  # noqa: SLF001
            composer_lists._block(out, header, [(s.text.strip(), view, s) for s in to_do_lines[:6]])  # noqa: SLF001
            return True
    return False


def _left(out, rest: str, views: list, today: date) -> bool:  # noqa: ANN001
    stems = _list_subject(rest)
    if not stems:
        return False
    open_, finished = _tasks(views, stems)
    #: No list the subject names ("what do I need to buy" names a verb, not a
    #: list): the composer's own readers answer, as they did before the slots.
    if not open_ and not finished:
        return _left_in_prose(out, stems, views)
    _say_left(out, open_, finished, views, today)
    return True


def _say_left(out, open_: list, finished: list, views: list, today: date) -> None:  # noqa: ANN001
    """A list's open items under their count, or that nothing is left."""
    title = composer_lists._title((open_ or finished)[0][0])  # noqa: SLF001
    if not open_:
        out.lines.append(f"Nothing is left on {title}: all {len(finished)} items are done.")
    else:
        items = [(task_line.LEAD.sub("", task.text).strip(), v, task) for v, task in open_[:12]]
        composer_lists._block(out, f"{len(open_)} still to do on {title}:", items)  # noqa: SLF001
    _say_recorded(out, views, finished, today)


#: "Which books haven't I read yet", "what films are left to watch", "what do
#: I still need for camping", "what have I still got to do on the garden
#: jobs": the unticked items of the list named, by its title (L-chat-8402).
_DONE_AS = r"read|watched|seen|bought|packed|done|finished|visited|tried|played|listened\s+to|cooked|made|paid|booked|sent|called|got|ticked(?:\s+off)?"
_NAMED_LEFT = tuple(lazy_compile(p, re.I) for p in (
    rf"^(?:which|what)\s+(?P<list>.+?)\s+(?:have\s*n['’]?t\s+i|have\s+i\s+(?:still\s+)?not)\s+(?:yet\s+)?(?:{_DONE_AS})(?:\s+yet)?$",
    r"^(?:which|what)\s+(?P<list>.+?)\s+(?:are|is|do\s+i\s+have)\s+(?:still\s+)?(?:left\s+)?to\s+(?:read|watch|see|buy|pack|do|get|visit|try|play)$",
    r"^what\s+(?:else\s+)?(?:do|should)\s+i\s+(?:still\s+)?(?:need|have)(?:\s+to\s+(?:get|buy|pack|bring|take|do))?\s+for\s+(?P<list>.+)$",
    r"^what\s+(?:else\s+)?have\s+i\s+(?:still\s+)?got\s+(?:left\s+)?to\s+(?:do|get|buy|pack)\s+(?:on|for|from)\s+(?P<list>.+)$",
))


def _named_left(out, q: str, views: list, today: date) -> bool:  # noqa: ANN001
    """The open items of the list whose title or filing names what was asked;
    False when no list is called that, so another list never stands in."""
    found = next((m for p in _NAMED_LEFT if (m := p.match(q))), None)
    stems = _stems(re.sub(r"^(?:(?:the|my|our)\s+)+|\s+(?:trip|list)$", "", found.group("list"), flags=re.I)) if found else []
    #: "Reading pile books": the list's own name, then the kind of thing on it.
    for want in (stems, stems[:-1]):
        held = [v for v in sorted(views, key=lambda v: v.rank) if want and all(s in v.title_words or s in v.filed_words for s in want)]
        if view := next((v for v in held if any(t.kind == "task" for t in v.sentences)), None):
            _say_left(out, *_open_and_done(view, views), views, today)
            return True
    return False


def _open_and_done(view, views: list) -> tuple[list, list]:  # noqa: ANN001
    """One list's items still to do, and those ticked or recorded as done by a later note."""
    tasks = [(view, t) for t in view.sentences if t.kind == "task"]
    done = [pair for pair in tasks if pair[1].done or recorded_later(views, view, pair[1])]
    return [pair for pair in tasks if pair not in done], done


def _say_recorded(out, views: list, done: list, today: date) -> None:  # noqa: ANN001
    """The items a later note records as done though their box is not ticked."""
    for v, task in done:
        if task.done or not (got := recorded_later(views, v, task)):
            continue
        out.lines.append(f"{_cap(_note_of(got[0], today))} records {realise.in_quotes(_DOING_END.split(_task_name(task), 1)[0])} as done, though its box is not ticked.")
        composer_lists._cite(out, got[0], got[1], out.lines[-1])  # noqa: SLF001


_TICKED_WORDS = frozenset({"checked", "ticked", "done", "bought", "got", "completed", "finished", "packed"})
_OPEN_WORDS = frozenset({"left", "open", "unchecked", "unticked", "remaining", "outstanding"})
_COUNT_VERBS = frozenset({"are", "is", "have", "has", "did", "do", "were", "was"})
_COUNT_FILLER = frozenset({"of", "the", "my", "items", "item", "things", "thing", "tasks", "boxes", "on", "in", "list"})


def _counted_ask(q: str) -> tuple[list[str], bool] | None:
    """"How many grocery items are checked off" -> (grocery stems, True);
    the same ask about the open ones -> (packing, False).
    Read word by word (CodeQL)."""
    tokens = _TODO_LIST.sub("todo", re.sub(r"[^\w' -]", " ", q.lower())).replace("-", " ").split()
    if tokens[:2] != ["how", "many"]:
        return None
    at = next((i for i, t in enumerate(tokens) if i > 1 and t in _COUNT_VERBS), None)
    tail = set(tokens[at:]) if at else set()
    ticked, still = bool(tail & _TICKED_WORDS), bool(tail & _OPEN_WORDS) or "to do" in " ".join(tokens[at or 0:])
    if at is None or ticked == still:
        return None
    stems = _stems(" ".join(t for t in tokens[2:at] if t not in _COUNT_FILLER)) or _list_after_state(tokens, at)
    return (stems, ticked) if stems else None


def _list_after_state(tokens: list[str], at: int) -> list[str]:
    """"How many items are left on the shopping list": the list is named after the state (L103)."""
    marked = next((i for i, t in enumerate(tokens) if i > at and t in ("on", "in", "from")), None)
    if marked is None:
        return []
    after = [t for t in tokens[marked + 1 :] if t not in _COUNT_FILLER]
    return _stems(" ".join(after)) or [w for w in ("todo", "checklist") if w in after]


def _counted(out, q: str, views: list) -> bool:  # noqa: ANN001
    """How many of a checklist's items are ticked, or left unticked, named."""
    asked = _counted_ask(q)
    if not asked:
        return False
    open_, finished = _tasks(views, asked[0])
    if not open_ and not finished:
        return False
    picked = finished if asked[1] else open_
    view = (open_ or finished)[0][0]
    names = [task_line.LEAD.sub("", t.text).strip().rstrip(".") for _v, t in picked]
    state = "ticked off" if asked[1] else "still open"
    total = len(open_) + len(finished)
    line = f"{realise.count_word(len(picked)).capitalize()} of {realise.count_word(total)} {'is' if len(picked) == 1 else 'are'} {state} on {composer_lists._title(view)}"  # noqa: SLF001
    line += f": {realise.join_items(names)}." if names else "."
    out.lines.append(line)
    for v, task in picked:
        composer_lists._cite(out, v, task, line)  # noqa: SLF001
    return True


#: "Is the passport packed", "is everything bought yet", "what's unpacked",
#: "what have I ticked off": one checklist state, read the same by every
#: phrasing (audit 1030 Z56).
_STATE = r"packed|bought|ticked(?:\s+off)?|checked(?:\s+off)?|done|finished|completed|sorted|booked|crossed\s+off"
_IS_STATE = lazy_compile(rf"^(?:is|are|has|have)\s+(?:all\s+(?:of\s+)?)?(?P<obj>.+?)\s+(?:been\s+)?(?P<verb>{_STATE})(?:\s+(?:yet|already))?$", re.I)
_UN_STATE = lazy_compile(r"^what(?:'s|\s+is|\s+are)?\s+(?:still\s+)?(?:un(?P<un>packed|ticked|checked|bought|done)|(?:not|isn['’]?t|aren['’]?t)\s+(?P<not>packed|ticked|checked|bought|done)(?:\s+(?:off|yet))?)(?:\s+(?:in|on|from|of)\s+(?:my\s+|the\s+|our\s+)?(?P<place>\S.*?))?$", re.I)
_TICKED_SO_FAR = lazy_compile(r"^what(?:'s|\s+have\s+i|\s+did\s+i|\s+i've)\s+(?:i\s+)?(?:tick(?:ed)?|check(?:ed)?|cross(?:ed)?)(?:\s+off)?(?:\s+(?:so\s+far|already|yet))?"
    r"(?:\s+(?:on|in|from|of|off)\s+(?:my\s+|the\s+|our\s+)?(?P<place>\S.*?))?$|"
    r"^(?:which|what)\s+(?:tasks|items|things|todos)\s+(?:(?:are|is|have\s+i|did\s+i)\s+(?:now\s+)?(?:done|tick(?:ed)?|check(?:ed)?|complete(?:d)?|finish(?:ed)?|cross(?:ed)?)(?:\s+off)?(?:\s+(?:so\s+far|already|yet))?)$|"
    r"^(?:show|list|give|find|what\s+are)(?:\s+me)?\s+(?:all\s+)?(?:of\s+)?(?:my|the)\s+(?:done|ticked(?:\s+off)?|completed|finished|checked(?:\s+off)?)\s+(?:items?|tasks?|todos?|things)$", re.I)
#: "What is left to do", "what haven't I finished": the
#: open items of every checklist, no list named (round 2 E21).
_BARE_STATE = frozenset({"ticked", "checked", "done"})
_ALL_OPEN = lazy_compile(r"^(?:what|which)\s+(?:tasks|items|things|todos)\s+(?:are|is)\s+(?:still\s+)?(?:open|outstanding|left|unticked|remaining|pending|not\s+done)$|^what(?:'s|\s+is|\s+are)?\s+(?:still\s+)?(?:left|outstanding|remaining)(?:\s+to\s+do)?$|^what\s+(?:haven't|have\s+not|hasn't)\s+i\s+(?:done|finished|ticked(?:\s+off)?|completed|checked(?:\s+off)?|packed|bought)(?:\s+yet)?$", re.I)
_EVERYTHING = frozenset({"everything", "all", "it all", "all of it", "everything on the list"})


def _task_name(task) -> str:  # noqa: ANN001
    return task_line.LEAD.sub("", task.text).strip().rstrip(".")


def _all_of(out, open_: list, done: list) -> None:  # noqa: ANN001
    """Whether a whole list is done, said with what is open."""
    view = (open_ or done)[0][0]
    title = composer_lists._title(view)  # noqa: SLF001
    if open_:
        names = realise.join_items([_task_name(t).lower() for _v, t in open_])
        out.lines.append(f"Not yet: {realise.count_word(len(open_))} of {realise.count_word(len(open_) + len(done))} still open on {title}: {names}.")
    else:
        out.lines.append(f"Yes, all {realise.count_word(len(done))} items on {title} are ticked off.")
    for v, task in open_ or done:
        composer_lists._cite(out, v, task, out.lines[-1])  # noqa: SLF001


def _item_state(out, stems: list[str], views: list, today: date) -> bool:  # noqa: ANN001
    """Yes or no for one item: its own checklist line, or the later note that
    records it."""
    for view in sorted(views, key=lambda v: v.rank):
        for task in (s for s in view.sentences if s.kind == "task" and _holds(s, stems)):
            if not task.done and (got := recorded_later(views, view, task)):
                _later_line(out, got, view, today, asks_done=True)
            else:
                _verdict(out, view, task, "")
            return True
    return False


def _is_state(out, found, views: list, today: date) -> bool:  # noqa: ANN001
    obj, verb = " ".join(found.group("obj").lower().split()), found.group("verb").lower().split()[0]
    if obj in _EVERYTHING:
        open_, done = _tasks(views, _stems(verb))
        if open_ or done:
            _all_of(out, open_, done)
            return True
        return False
    return _item_state(out, _stems(obj), views, today)


def _ticked_so_far(out, views: list) -> bool:  # noqa: ANN001
    """Every ticked item, by the note it is in."""
    ticked = [(v, s) for v in sorted(views, key=lambda v: v.rank) for s in v.sentences if s.kind == "task" and s.done]
    if not ticked:
        return False
    notes = len({id(v) for v, _s in ticked})
    header = f"You have ticked off {realise.count_word(len(ticked))} item{'s' if len(ticked) != 1 else ''} across {realise.count_word(notes)} note{'s' if notes != 1 else ''}:"
    composer_lists._block(out, header, [(f"{_task_name(s)}, in {composer_lists._title(v)}", v, s) for v, s in ticked[:12]])  # noqa: SLF001
    return True


def _open_everywhere(out, views: list) -> bool:  # noqa: ANN001
    """Every checklist item not yet ticked, by the note it is in."""
    tasks = [(v, s) for v in sorted(views, key=lambda v: v.rank) for s in v.sentences if s.kind == "task"]
    if not tasks:
        return False
    open_ = [(v, s) for v, s in tasks if not s.done and not recorded_later(views, v, s)]
    if not open_:
        out.lines.append("Nothing is open: every checklist item is ticked off.")
        return True
    notes = len({id(v) for v, _s in open_})
    header = f"{realise.count_word(len(open_)).capitalize()} item{'s' if len(open_) != 1 else ''} still open across {realise.count_word(notes)} note{'s' if notes != 1 else ''}:"
    composer_lists._block(out, header, [(f"{_task_name(s)}, in {composer_lists._title(v)}", v, s) for v, s in open_[:12]])  # noqa: SLF001
    return True


def asks_state(question: str) -> bool:
    """Whether `question` asks a checklist's state by its verb ("what's
    unpacked", "what have I ticked off")."""
    q = " ".join(str(question or "").lower().split()).rstrip("?.!")
    return bool(_UN_STATE.match(q) or _TICKED_SO_FAR.match(q) or _ALL_OPEN.match(q))


#: "Is the library membership renewed", "is the laptop backed up", "is the
#: invoice paid": the be-verb and a participle ask what "did I renew it" asks
#: (second eye F9).
_IS_PASSIVE = lazy_compile(
    r"^(?:is|are|was|were|has|have)\s+(?:the\s+|my\s+|our\s+)?(?P<thing>.+?)\s+(?:been\s+)?(?P<verb>\w{3,}ed|paid|sent|bought|made|done|written|taken)(?:\s+(?:up|off|out|in|away|down))?(?:\s+(?:yet|already))?$",
    re.I,
)


def _was_done(out, found, views: list, today: date) -> bool:  # noqa: ANN001
    """The did-I answer for a passive question; False with no line that says
    the doing, so the ordinary readers keep what is not a checklist matter."""
    verb, thing = found.group("verb").lower(), found.group("thing")
    obj = _stems(thing)
    if not obj or _first_did(views, _verb_forms(verb), obj) is None:
        return False
    return _did(out, f"{verb} {thing}", views, today)


def _state(out, q: str, views: list, today: date) -> bool:  # noqa: ANN001
    """A checklist's state asked by its verb; False when `q` is not one."""
    if m := _IS_STATE.match(q):
        return _is_state(out, m, views, today)
    if m := _IS_PASSIVE.match(q):
        return _was_done(out, m, views, today)
    if m := _UN_STATE.match(q):
        bare = m.group("un") or m.group("not")
        #: A list named (the `place` group): its open items, not every checklist's.
        if m.group("place"):
            return _left(out, f"on {m.group('place')}", views, today)
        return _open_everywhere(out, views) if bare.lower() in _BARE_STATE else _left(out, bare, views, today)
    if _ALL_OPEN.match(q):
        return _open_everywhere(out, views)
    if (m := _TICKED_SO_FAR.match(q)) and m.group("place"):
        return _done_on(out, m.group("place"), views)
    return bool(m) and _ticked_so_far(out, views)


def _done_on(out, place: str, views: list) -> bool:  # noqa: ANN001
    """"What have I ticked off my todo list": that list's done items, not every checklist's (L-chat-993)."""
    open_, done = _tasks(views, _list_subject(f"on {place}"))
    if not open_ and not done:
        return False
    title = composer_lists._title((done or open_)[0][0])  # noqa: SLF001
    if not done:
        out.lines.append(f"Nothing on {title} is ticked off yet.")
        return True
    composer_lists._block(out, f"{len(done)} done on {title}:", [(_task_name(t), v, t) for v, t in done[:12]])  # noqa: SLF001
    return True


def _verdict(out, view, task, verb_said: str) -> None:  # noqa: ANN001
    text = task_line.LEAD.sub("", task.text).strip()
    if task.done:
        line = f"Yes, {realise.in_quotes(text)} is ticked off in {composer_lists._title(view)}."  # noqa: SLF001
    else:
        line = f"Not yet: {realise.in_quotes(text)} is still open in {composer_lists._title(view)}."
    out.lines.append(line)
    composer_lists._cite(out, view, task, line)  # noqa: SLF001


def _titled_sentence(views: list, verb: frozenset[str], obj):  # noqa: ANN001, ANN202
    """"Tickets £75 each, bought two" in the Concert note answers "did I buy the concert tickets" (R9-7)."""
    return next(((v, s) for v in sorted(views, key=lambda v: v.rank) for s in v.sentences
                 if verb and not _holds(s, obj) and s.kind != "task" and _says_verb(s, verb) and _titled_holds(v, s, obj)), None)


def _titled_holds(view, s, obj) -> bool:  # noqa: ANN001
    """The sentence and its note's title together hold every word of the thing, the sentence at least one."""
    have = set(composer._words(s.text))  # noqa: SLF001
    both = have | set(view.title_words)
    return any(composer._holds(st, have) for st in obj) and all(composer._holds(st, both) for st in obj)  # noqa: SLF001


def _first_did(views: list, verb: frozenset[str], obj):  # noqa: ANN001
    """The (view, sentence) that says the doing: a task that holds the object
    and the verb at once, else prose that does, else a task that holds the
    object alone ("[ ] Buy mint" does not answer "did I water the mint"
    while a line says the watering)."""
    said = task = None
    for view in sorted(views, key=lambda v: v.rank):
        for s in view.sentences:
            if not _holds(s, obj):
                continue
            if s.kind == "task":
                task = task or (view, s)
                if _says_verb(s, verb):
                    return view, s
            elif _says_verb(s, verb):
                said = said or (view, s)
    return next(filter(None, (said, task, _titled_sentence(views, verb, obj))), None)


#: A bullet, with its box when it has one, taken off before a line's words are said.
_MARKED = lazy_compile(r"^\s*[-*]\s*(?:\[[ xX]\]\s*)?")
_OPEN_BOX = lazy_compile(task_line.named(task_line.OPEN), re.M)


def open_doings(content: str) -> list[str]:
    """What each unticked checkbox line asks ("Renew library membership"),
    so the route can fetch the notes that may record it done."""
    found = [_DOING_END.split(m.group(2).strip(), 1)[0].strip() for m in _OPEN_BOX.finditer(content or "")]
    return [d for d in found if len(d.split()) >= 2]


#: "Did I write about the conference": a note that names the conference is
#: the writing, whatever verb it uses (audit 1030 Z18).
_WRITING = frozenset({"write", "written", "wrote", "mention", "mentioned", "note", "noted", "record", "recorded", "log", "logged", "jot", "jotted"})


def _note_of(view, today: date) -> str:  # noqa: ANN001
    day = view.written
    return f"your note of {composer_lists._day(day, today)}" if day else "one note"  # noqa: SLF001


def _title_of(view, s) -> str:  # noqa: ANN001
    """The note's title when its sentence does not say it, so the answer names the note (R9-7)."""
    held = set(composer._words(s.text))  # noqa: SLF001
    return view.title if getattr(view, "titled", False) and view.title and not set(view.title_words) & held else ""


def _say_line(out, view, s, lead: str, via: str = "") -> None:  # noqa: ANN001
    text = _MARKED.sub("", s.text).strip()
    out.lines.append(f"{lead}: {text.rstrip('.') + f' ({via}).' if via else text}")
    composer_lists._cite(out, view, s, s.text)  # noqa: SLF001


def _named(view, today: date) -> str:  # noqa: ANN001
    """A titled note is named by its title, an untitled one by its day (R9-7)."""
    return f"your {realise.in_quotes(view.title)} note" if getattr(view, "titled", False) and view.title else _note_of(view, today)


def _cap(text: str) -> str:
    """First letter up, the rest as written (a note's title keeps its capitals)."""
    return text[:1].upper() + text[1:]


def _imperative_of(text: str, verb_word: str) -> bool:
    """"Call mum about christmas plans", or "Family: call mum", opens with the verb asked ("did I call mum"): a to-do, not a record (R9-7)."""
    first = (re.findall(r"[A-Za-z']+", _MARKED.sub("", re.sub(r"^[^:.]{2,40}:\s+", "", text))) or [""])[0].lower()
    typed = verb_word.lower()
    #: "have I called mum" meets "Call mum": the question's verb is read by its stem (audit 2 G1).
    bare = {typed} | ({typed[:-2], typed[:-1], re.sub(r"(.)\1ed$", r"\1", typed)} if typed.endswith("ed") else set()) | ({typed[:-3]} if typed.endswith("ing") else set())
    return bool(first) and first in bare and not first.endswith("ed")


#: A line that lists what is still to come ("Three gates before then: ... the pricing page signed off") is a plan, not a record.
_GATE = lazy_compile(r"\b(?:gates?|before then|criteria|requirements?|conditions?|still to)\b", re.I)


def _newest_saying(views: list, verb: frozenset[str], obj, best):  # noqa: ANN001, ANN202
    """The (view, sentence) of the newest note that says the doing, when one is
    newer than `best`: "Pricing page still not signed off" (today) outranks
    the plan that lists it (September), so the newest dated fact leads (audit 2 G1)."""
    if best is None or best[1].kind == "task" or not best[0].written:
        return best
    newer = [(v, s) for v in views if v.written and v.written > best[0].written
             for s in v.sentences if s.kind != "task" and _holds(s, obj) and _says_verb(s, verb)]
    return max(newer, key=lambda vs: vs[0].written) if newer else best


def _say_did(out, view, s, verb_word: str, today: date) -> None:  # noqa: ANN001
    if s.kind == "task":
        _verdict(out, view, s, verb_word)
    elif _UNDONE.search(s.text):
        _say_line(out, view, s, f"No, {_note_of(view, today)} says")
    elif planned(s.text) or _GATE.search(s.text) or recognise_reminders.scheduled_for_later(s.text) or _imperative_of(s.text, verb_word):
        _say_line(out, view, s, f"Not yet, as far as your notes go. {_cap(_note_of(view, today))} only plans it")
    else:
        _say_line(out, view, s, f"Yes, {_note_of(view, today)} says so", via=_title_of(view, s))


def _not_said(out, views: list, obj, words: list[str], today: date, verb: frozenset[str] = frozenset()) -> None:  # noqa: ANN001
    """No note says the doing: the nearest note that names the thing, or a
    plain no, never the question echoed back ("says you written")."""
    thing = _yours(_asked_thing(words))
    seen = _first_did(views, frozenset(), obj)
    if seen:
        _say_line(out, seen[0], seen[1], f"No note of yours says so. {_cap(_named(seen[0], today))} mentions {thing}")
    elif empty := next((v for v in views if not v.sentences and _titled_for(v, obj)), None):
        line = f"Your {composer_lists._title(empty)} note has a title but nothing written under it, so it does not say."  # noqa: SLF001
        out.lines.append(line)
        out.rows.append({"sentence": line, "note_id": empty.note.get("source_id", empty.id), "source": empty.title,
                         "start": 0, "end": 0, "score": 1.0, "digest": True})
    elif titled := _titled_first(views, obj, verb):
        _say_line(out, *titled, f"Your {composer_lists._title(titled[0])} note does not say it outright, but it has")  # noqa: SLF001
    elif near := _nearest(views, obj):
        _say_line(out, *near, f"No note of yours says so. The closest is {_note_of(near[0], today)}")
    elif words[0].lower() in _TRIP_VERBS and (place := _titled_any(views, obj)):
        #: "have I been to Tokyo" with a Tokyo trip note: the note is the nearest thing, not "nothing" (R3-21, E3).
        _say_line(out, *place, f"No note of yours says so. Your {composer_lists._title(place[0])} note only has")  # noqa: SLF001
    else:
        out.lines.append(f"I found nothing in your notes about {thing}.")


#: A trip is the one doing whose note is titled for the place, with nothing on the verb in it (R3-21);
#: "did I book the hotel" is not offered a line that says nothing of booking.
_TRIP_VERBS = frozenset({"been", "go", "went", "gone", "visit", "visited", "travel", "travelled", "traveled", "fly", "flew", "flown"})


def _titled_any(views: list, obj: list[str]):  # noqa: ANN202
    """The (view, first sentence) of the best-ranked note titled for the thing, whatever it says."""
    return next(((v, v.sentences[0]) for v in sorted(views, key=lambda v: v.rank) if v.sentences and _titled_for(v, obj)), None)


def _yours(thing: str) -> str:
    """"my Q1 running goal" said back is "your Q1 running goal" (the one shifter, L-chat-331)."""
    return realise.shift_person(thing)


def _titled_for(view, obj: list[str]) -> bool:  # noqa: ANN001
    return bool(obj) and all(composer._holds(st, view.title_words) for st in obj)  # noqa: SLF001


def _titled_first(views: list, obj: list[str], verb: frozenset[str]):  # noqa: ANN202
    """The (view, sentence) of a note titled for the thing ("Hotel Alfama" for
    "did I book the hotel") whose sentence says the doing ("Booking reference
    HA-77421"): the title is not in its sentences, so "found nothing" beside
    that note was wrong (round 1 D4). A note with no sentence on the verb is
    not offered: its first line is no news of the doing (review 4)."""
    if not verb:
        return None
    for view in sorted(views, key=lambda v: v.rank):
        if _titled_for(view, obj):
            for s in view.sentences:
                if _says_verb(s, verb):
                    return view, s
    return None


def _nearest(views: list, obj: list[str]):  # noqa: ANN202
    """The sentence that holds most of the thing, its note's title counted
    ("Q1: run a 10k" in Q1 goals for "my Q1 running goal"), when it holds
    at least two of its words; None otherwise."""
    best, score = None, 1
    for view in sorted(views, key=lambda v: v.rank):
        for s in view.sentences:
            have = set(composer._words(s.text)) | set(view.title_words)  # noqa: SLF001
            hits = sum(1 for st in obj if composer._holds(st, have))  # noqa: SLF001
            if hits > score:
                best, score = (view, s), hits
    return best


#: "Did I like the ramen place": the note rarely says "like"; it says "8/10,
#: the broth was great". A taste verb is answered by what the note says of
#: the thing, verdict left to the person (2026-10-30 sweep).
_TASTE = frozenset({"like", "enjoy", "love", "hate", "rate", "mind"})


_VERDICT = lazy_compile(
    r"\b(?:lov|lik|enjoy|hat|dislik|great|good|bad|boring|amazing|favou?rite|meh|okay|brilliant|terrible|awful|excellent|disappoint)\w*"
    r"|\b\d+(?:\.\d)?\s*/\s*(?:10|5)\b|\bstars?\b",
    re.I,
)


def _titled(view, stems: list[str]) -> bool:  # noqa: ANN001
    have = set(composer._words(getattr(view, "title", "") or ""))  # noqa: SLF001
    return bool(stems) and getattr(view, "titled", False) and all(s in have for s in stems)


def _taste_said(views: list, stems: list[str]):  # noqa: ANN001
    """The (view, sentences) that give a verdict on the thing: the note named
    for it first, whose lines are about it without naming it ("# Piranesi /
    Loved it. 9/10"), then any line that names it and judges (audit 1030 Z11:
    "did I like Piranesi" quoted the reading list)."""
    for view in sorted(views, key=lambda v: (not _titled(v, stems), v.rank)):
        own = _titled(view, stems)
        said = [s for s in view.sentences if _VERDICT.search(s.text) and (own or _holds(s, stems))]
        if said:
            return view, said[:2]
    return None


def _say_taste(out, view, said: list, today: date) -> None:  # noqa: ANN001
    day = view.written
    where = f"Your {view.title} note" if getattr(view, "titled", False) and view.title else "Your note"
    when = f" of {composer_lists._day(day, today)}" if day else ""  # noqa: SLF001
    text = " ".join(_MARKED.sub("", s.text).strip() for s in said)
    out.lines.append(f"{where}{when} says: {text}")
    for s in said:
        composer_lists._cite(out, view, s, s.text)  # noqa: SLF001


def _did(out, rest: str, views: list, today: date) -> bool:  # noqa: ANN001
    words = rest.split()
    if len(words) < 2:
        return False
    verb = _verb_forms(words[0])
    obj = _stems(_asked_thing(words))
    if not obj:
        return False
    if words[0] in _TASTE and (best := _taste_said(views, obj) or _one_line(_first_did(views, frozenset(), obj))):
        _say_taste(out, *best, today)
        return True
    if words[0].lower() in _WRITING and (seen := _first_did(views, frozenset(), obj)):
        _say_line(out, *seen, f"Yes, {_note_of(seen[0], today)} mentions {_asked_thing(words)}")
        return True
    best = _first_did(views, verb, obj)
    if best is not None and best[1].kind == "task" and not best[1].done:
        best = _done_later(views, verb, obj, best[0]) or best
    best = _newest_saying(views, verb, obj, best)
    if best is None:
        _not_said(out, views, obj, words, today, verb)
        return True
    _say_did(out, *best, words[0], today)
    return True


def _need_to(out, rest: str, views: list, today: date) -> bool:  # noqa: ANN001
    """An open box that holds the doing is a yes, a ticked one a no; a note named for it ("Renew passport") is a yes."""
    obj = _stems(rest)
    if len(obj) < 2:
        return False
    found = _first_did(views, frozenset(), obj)
    if found is not None and found[1].kind == "task":
        view, task = found
        text = task_line.LEAD.sub("", task.text).strip()
        line = (f"No, {realise.in_quotes(text)} is ticked off in {composer_lists._title(view)}." if task.done  # noqa: SLF001
                else f"Yes, {realise.in_quotes(text)} is still open in {composer_lists._title(view)}.")
        out.lines.append(line)
        composer_lists._cite(out, view, task, line)  # noqa: SLF001
        return True
    titled = next((v for v in sorted(views, key=lambda v: v.rank) if not v.sentences and v.title and _titled_for(v, obj)), None)
    if titled is None:
        return False
    day = f" ({composer_lists._day(titled.written, today)})" if titled.written else ""  # noqa: SLF001
    line = f"Yes: your note {realise.in_quotes(titled.title)}{day} says to."
    out.lines.append(line)
    out.rows.append({"sentence": line, "note_id": titled.note.get("source_id", titled.id), "source": titled.title,
                     "start": 0, "end": 0, "score": 1.0, "digest": True})
    return True


def _later_line(out, got, view, today: date, *, asks_done: bool) -> None:  # noqa: ANN001
    """An item done in a later note, its box never ticked: that note is the
    record, said as the note (second eye F3), never as a tick."""
    later, said = got
    line = f"{'Yes' if asks_done else 'No'}, {_note_of(later, today)} ({composer_lists._title(later)}) says it is done; the box in {composer_lists._title(view)} is still unticked."  # noqa: SLF001
    out.lines.append(line)
    composer_lists._cite(out, later, said, line)  # noqa: SLF001


def _is_still(out, rest: str, views: list, today: date, *, asks_done: bool = False) -> bool:  # noqa: ANN001
    """Only a checklist line answers; with none, the question goes on to the
    readers that know prose ("Is the empty-title bug done?")."""
    words = rest.split()
    if len(words) < 2:
        return False
    verb, obj = _verb_forms(words[0]), _stems(_asked_thing(words))
    best = _first_did(views, verb, obj) if obj else None
    if best is None or best[1].kind != "task":
        return False
    view, task = best
    text = task_line.LEAD.sub("", task.text).strip()
    title = composer_lists._title(view)  # noqa: SLF001
    if not task.done and (got := recorded_later(views, view, task)):
        _later_line(out, got, view, today, asks_done=asks_done)
        return True
    if asks_done:
        line = f"Yes, {realise.in_quotes(text)} is ticked off in {title}." if task.done else f"Not yet: {realise.in_quotes(text)} is still open in {title}."
    else:
        line = f"No, {realise.in_quotes(text)} is ticked off in {title}." if task.done else f"Yes, {realise.in_quotes(text)} is still open in {title}."
    out.lines.append(line)
    composer_lists._cite(out, view, task, line)  # noqa: SLF001
    return True


def _is_done(out, rest: str, views: list, today: date) -> bool:  # noqa: ANN001
    return _is_still(out, rest, views, today, asks_done=True)


def _one_line(found):  # noqa: ANN001, ANN202
    return (found[0], [found[1]]) if found else None


def _when_said(view, sentence, today: date) -> date | None:  # noqa: ANN001
    for day, at in composer_named_days._days_named(view, today, "past"):  # noqa: SLF001
        if sentence.start <= at < sentence.end:
            return day
    return view.written


def _since_found(views: list, verb: list[str], obj: list[str], today: date) -> list:
    """The dated sentences that say the verb with the object, the object
    being in the sentence or in its note's title or filing ("I called her"
    in the Sara note); audit 1030 Z22."""
    found = []
    for view in views:
        head = set(view.title_words) | set(view.filed_words)
        for s in view.sentences:
            if s.kind == "task" and not s.done:
                continue
            have = set(composer._words(s.text))  # noqa: SLF001
            if all(v in have for v in verb) and all(o in have or o in head for o in obj):
                day = _when_said(view, s, today)
                #: "Ran twice" in a week's review is two runs in that week, on no day
                #: of its own: not the last day (audit 1031 C15).
                if day == view.written and composer_doings._HOW_MANY.search(s.text):  # noqa: SLF001
                    continue
                if day and day <= today:
                    found.append((day, view, s))
    return found


def _since(out, rest: str, views: list, today: date) -> bool:  # noqa: ANN001
    words = rest.split()
    verb, obj = _stems(words[0]) if words else [], _stems(" ".join(words[1:]))
    if not verb:
        return False
    found = _since_found(views, verb, obj, today)
    if not found:
        out.lines.append(f"Your notes do not say when you {rest}, so I cannot work out how long it has been.")
        return True
    day, view, s = max(found, key=lambda f: f[0])
    n = (today - day).days
    ago = "today" if n == 0 else "yesterday" if n == 1 else f"{n} days ago"
    line = f"It was {composer_lists._day(day, today)}, {ago}."  # noqa: SLF001
    out.lines.append(line)
    composer_lists._cite(out, view, s, line)  # noqa: SLF001
    return True


def _pair(out, q: str, views: list, today: date) -> bool:  # noqa: ANN001
    """"Compare the two lentil soup notes": both sides, side by side, or which
    side is missing (audit 1029 C36). Read in code, not by a pattern, so a long
    question costs nothing."""
    low = _pair_subject(q)
    if low is None:
        return False
    stems = _stems(low)
    if not stems:
        return False
    named = composer_body.subject_first(composer_body._notes_named_by(views, set(stems)), stems)  # noqa: SLF001
    if not named:
        return False
    if len(named) == 1:
        view = named[0]
        out.lines.append(f"You have only one {low} note, {composer_lists._title(view)}, so there is nothing to compare it with.")  # noqa: SLF001
        return True
    composer_side_by_side.say(out, named, low)
    return True


# --- value slots (audit 1029 C21): one table, one reader -----------------------------------
#
# "What temperature do I bake at", "when is the race", "how many km did I run
# on Sunday" each ask for a VALUE: a number with a unit, a date. The sentence
# that answers must hold it; a sentence that only names the subject ("I bake
# sourdough on Sundays") is not the answer. A slot kind is one row: how its
# question is read (`ask`) and how its value is read out of a sentence
# (`read`). Adding a kind adds a row, never a branch in `_value`.


class Ask(NamedTuple):
    """What a value question names: the subject words, a unit, a weekday."""

    subject: list[str]
    unit: str | None = None
    day: str | None = None


class Slot(NamedTuple):
    kind: str
    ask: Callable[[list[str]], Ask | None]
    read: Callable[[str, str | None], str | None]
    #: What is missing when no sentence holds it ("a temperature"); `{unit}`
    #: is the question's own unit word.
    noun: str
    #: The ordinary readers already word a value they find (a day is worked
    #: out against the note's own date, "tomorrow" in a July note is not
    #: tomorrow): the slot only speaks to say that no sentence holds one.
    plain: bool = False


_AUX = frozenset({"do", "did", "does", "should", "shall", "must", "can", "could", "will", "would", "have", "has"})
_SELF = frozenset({"i", "we"})
_DONE = frozenset({"did", "have", "has"})
#: Words that frame the question and are not the thing it is about.
_CUES = frozenset({"temperature", "temp", "degrees", "date", "day", "many", "much", "time", "when", "what", "which", "at", "to", "of"})
#: A superlative asks which note is first or next, the ranker's question.
_RANKED = frozenset({"next", "first", "last", "latest", "newest", "upcoming", "previous", "earliest"})
#: Regular pasts the unit and slot readers match by their lemma too; the
#: irregular ones are the stemmer's own (`composer_ask.IRREGULAR_PAST`).
_IRREGULAR = {**composer_ask.IRREGULAR_PAST, "baked": "bake", "cycled": "cycle", "walked": "walk"}
#: Unit aliases by the unit a question names; the first is how the note's own
#: figure is read back to the person.
_UNITS = {
    "km": ("km", "kms", "kilometre", "kilometres", "kilometer", "kilometers"),
    "miles": ("miles", "mile", "mi"),
    "minutes": ("minutes", "minute", "mins", "min"),
    "hours": ("hours", "hour", "hrs", "hr"),
    "pages": ("pages", "page", "pp"),
    "kg": ("kg", "kgs", "kilo", "kilos", "kilogram", "kilograms"),
    "steps": ("steps", "step"),
    "calories": ("calories", "calorie", "kcal", "cal"),
    "litres": ("litres", "litre", "liters", "liter", "l"),
    "cups": ("cups", "cup"),
    "reps": ("reps", "rep"),
    "words": ("words", "word"),
    "glasses": ("glasses", "glass"),
}
_UNIT_OF = {alias: unit for unit, aliases in _UNITS.items() for alias in aliases}


def _flat(words: list[str], drop=()) -> list[str]:  # noqa: ANN001
    return [w for w in words if w not in drop]


#: How a temperature is asked: "how hot is the oven", "what temp for the loaf",
#: "what oven setting", "how warm should the starter be" (audit 1030 Z25).
_HEAT = frozenset({"hot", "warm", "cold", "cool", "chilled", "temperature", "temp", "temps", "degrees", "setting", "heat"})
_COPULA = frozenset({"is", "are", "be", "was", "were", "need", "needs", "set", "for", "at", "oven", "ovens"})


def _ask_temperature(t: list[str]) -> Ask | None:
    """"what temperature do I bake at", "how hot is the oven": a temperature
    asked of something I do or keep."""
    if t[:2] == ["at", "what"]:
        t = t[1:]
    if t[:1] == ["how"] and len(t) > 2 and t[1] in _HEAT:
        rest = t[2:]
    elif t[:1] == ["what"] and len(t) > 2 and any(w in _HEAT for w in t[1:4]):
        rest = [w for w in t[1:] if w not in _HEAT]
    else:
        return None
    subject = _flat(rest, _AUX | _SELF | _COPULA | _FILLER)
    #: A bare "the oven" is what is baked in it: the notes say "bake at 230C".
    return Ask(subject or ["bake"]) if rest else None


def _ask_date(t: list[str]) -> Ask | None:
    """"when is the race", "when do I fly", "what is the beta date": a day.
    "When did I buy the kindle" is not one: a done thing is dated by the
    note that tells it, which the when-answer says (the gold's day lead)."""
    if len(t) >= 3 and t[0] == "when" and t[1] not in _DONE and (t[1] in _AUX or t[1] in ("is", "are", "am")):
        subject = _flat(t[2:], _SELF)
    elif len(t) >= 3 and t[0] == "what" and ("date" in t[1:6] or "day" in t[1:6]):
        if any(w in t for w in ("today", "tomorrow", "yesterday", "week", "month", "year")):
            return None
        subject = _flat(t[1:], ("is", "are", "the", "my", "date", "day", "of", "on", "for"))
    else:
        return None
    return Ask(subject) if subject and not _RANKED & set(subject) else None


def _ask_quantity(t: list[str]) -> Ask | None:
    """"how many km did I run on Sunday": a count of a unit I did."""
    if len(t) < 6 or t[0] != "how" or t[1] not in ("many", "much") or t[2] not in _UNIT_OF or t[3] not in _AUX or t[4] not in _SELF:
        return None
    day = next((w for w in t[5:] if w in WEEKDAYS_LOWER), None)
    rest = _flat(t[5:], (*WEEKDAYS_LOWER, "on", "in", "during", "last", "this", "today", "yesterday", "week", "weekend"))
    return Ask(rest, _UNIT_OF[t[2]], day) if rest else None


#: Words that make a bare follow-on a slot of the note before ("how long", "how fast"): never searched for.
SLOT_CUES = frozenset({"long", "fast", "far", "quick", "quickly"})
_TRAVEL = frozenset({"going", "travelling", "traveling", "flying", "coming", "meeting", "visiting", "staying", "go", "travel", "fly", "come", "meet"})
_DOINGS = frozenset({"take", "takes", "bake", "cook", "boil", "rest", "last", "lasts", "simmer", "roast", "fry", "wait", "prove"})
_POSSESSIVE = frozenset({"my", "our", "the", "his", "her", "their", "a"})
_FRAME_WORDS = frozenset({"about", "to", "for", "the", "my", "it", "take", "takes", "does", "who", "with", "how"})


def _ask_duration(t: list[str]) -> Ask | None:
    """"how long do I bake it", "how long does it take about banana bread": minutes or hours of
    something done. "How long since" or "until" is a date sum, read elsewhere."""
    if t[:2] != ["how", "long"] or {"since", "until", "till", "ago", "been", "away", "left"} & set(t):
        return None
    #: A doing ("how long do I bake it") or the bound follow-on ("how long about banana bread"), not "how long is the trip".
    #: "my last run" is the latest one (a ranked noun), not "how long does it last".
    ranked = {w for i, w in enumerate(t) if w == "last" and t[i - 1] in _POSSESSIVE}
    if not (_AUX & set(t) or _DOINGS & (set(t) - ranked) or t[2:3] == ["about"]):
        return None
    subject = _flat(t[2:], _AUX | _SELF | _COPULA | _FILLER | _FRAME_WORDS)
    return Ask(subject) if subject else None


def _ask_companion(t: list[str]) -> Ask | None:
    """"who am I going with": the name after "with" in the sentence that says where or what."""
    if t[:1] != ["who"] or "with" not in t or not _TRAVEL & set(t):
        return None
    subject = _flat(t, _AUX | _SELF | _COPULA | _FILLER | _FRAME_WORDS | _TRAVEL)
    return Ask(subject) if subject else None


def _ask_pace(t: list[str]) -> Ask | None:
    """"how fast" after a run: the time over the distance."""
    if t[:2] != ["how", "fast"]:
        return None
    subject = _flat(t[2:], _AUX | _SELF | _COPULA | _FILLER | _FRAME_WORDS)
    return Ask(subject) if subject else None


@functools.cache
def _temperature_pattern() -> re.Pattern[str]:
    return re.compile(r"(?<![\w.])\d{2,3}(?:[.,]\d)?\s?(?:[°º]\s?[CFcf]?|(?i:degrees?|deg)\b|[CF]\b)|(?i:gas\s+mark\s+\d)")


@functools.cache
def _quantity_pattern(unit: str) -> re.Pattern[str]:
    aliases = "|".join(sorted(_UNITS.get(unit, (unit,)), key=len, reverse=True))
    return re.compile(rf"(?<![\w.,])\d+(?:[.,]\d+)?\s?(?i:{aliases})\b")


def _read_temperature(text: str, unit: str | None) -> str | None:
    found = _temperature_pattern().search(text)
    return found.group(0).strip() if found else None


def _read_quantity(text: str, unit: str | None) -> str | None:
    found = _quantity_pattern(_UNIT_OF.get(unit or "", unit or "")).search(text) if unit else None
    return found.group(0).strip() if found else None


def _read_duration(text: str, unit: str | None) -> str | None:
    """The first time span, read with the unit table's own spellings ("50 minutes", "2 hours")."""
    found = [m for u in ("minutes", "hours") if (m := _quantity_pattern(u).search(text))]
    return min(found, key=lambda m: m.start()).group(0).strip() if found else None


def _read_companion(text: str, unit: str | None) -> str | None:
    found = re.search(r"\bwith ((?:(?:Dr|Mr|Mrs|Ms) )?[A-Z][\w'’-]+(?: and [A-Z][\w'’-]+)?)", text)
    return found.group(1) if found else None


def _read_pace(text: str, unit: str | None) -> str | None:
    """"5 km in 27:40" as written, with the pace a unit worked out ("5:32 a km")."""
    found = re.search(r"(?<![\w.,])(\d+(?:\.\d+)?)\s?([a-z]{1,5}) in (\d{1,2}):(\d{2})\b", text)
    if not found or not float(found.group(1)):
        return None
    pace = (int(found.group(3)) * 60 + int(found.group(4))) / float(found.group(1))
    return f"{found.group(1)} {found.group(2)} in {found.group(3)}:{found.group(4)}, {int(pace // 60)}:{int(pace % 60):02d} a {found.group(2)}"


#: A week, a month or a year told from the note's own day; which one does not matter here.
_POINTED = lazy_compile(r"(?:(?:later|earlier|early|late) )?(?:this|next|last) (?:week|weekend|month|year)", re.I)
#: A day that comes round: "on Thursdays", "every Wednesday", "each other Monday". A day for "what day is it", though no date.
_WEEKLY = lazy_compile(rf"\b(?:(?:every|each)\s+(?:other\s+|second\s+)?(?:{'|'.join(WEEKDAYS_LOWER)})s?|(?:{'|'.join(WEEKDAYS_LOWER)})s)\b", re.I)


def _read_date(text: str, unit: str | None) -> str | None:
    """The first time phrase that names a day: a date (not a bare "May"), else a day that comes round."""
    for _start, _end, phrase in when_words.find(text):
        if recognise.names_a_day(phrase) or _POINTED.fullmatch(phrase.strip()):
            return phrase
    weekly = _WEEKLY.search(text)
    return weekly[0] if weekly else None


#: The table. A new kind is a row here.
SLOTS = (
    Slot("temperature", _ask_temperature, _read_temperature, "temperature"),
    Slot("time", lambda t: Ask(w) if (w := composer_notime.time_subject(t)) else None, composer_notime.read_time, "time"),
    Slot("date", _ask_date, _read_date, "date", plain=True),
    Slot("quantity", _ask_quantity, _read_quantity, "number of {unit}"),
    Slot("duration", _ask_duration, _read_duration, "duration"),
    Slot("companion", _ask_companion, _read_companion, "name"),
    Slot("pace", _ask_pace, _read_pace, "pace"),
)


def read_value(kind: str, text: str, unit: str | None = None) -> str | None:
    """The value of slot `kind` in `text` ("230C", "12 km", "14 November"), or None."""
    slot = next((s for s in SLOTS if s.kind == kind), None)
    return slot.read(text, unit) if slot else None


def _norm(text: str) -> list[str]:
    return [_IRREGULAR.get(w, w) for w in composer._words(text)]  # noqa: SLF001


def _subject_stems(subject: list[str]) -> list[str]:
    seen: list[str] = []
    for w in _norm(" ".join(subject)):
        if w not in _FILLER and w not in _CUES and w not in _AUX and w not in seen:
            seen.append(w)
    return seen


def _score(view, sentence, stems: list[str]) -> int:  # noqa: ANN001
    """How much of the subject a sentence and its note's title and filing hold:
    twice for the sentence's own words, once for the heading's."""
    have = set(_norm(sentence.text))
    head = set(view.title_words) | set(view.filed_words)
    return sum(2 * composer._holds(s, have) + composer._holds(s, head) for s in stems)  # noqa: SLF001


def _weekday_fits(ask: Ask, view, sentence) -> int:  # noqa: ANN001
    """1 when the sentence names the weekday asked, -1 when it names another
    (so "On Saturday I ran 5 km" is not Sunday's answer), else 0."""
    if not ask.day:
        return 0
    named = {w for w in re.split(r"\W+", sentence.text.lower()) if w in WEEKDAYS_LOWER}
    if named:
        return 1 if ask.day in named else -1
    return 1 if view.written and WEEKDAYS_LOWER[view.written.weekday()] == ask.day else 0


#: Where a sentence splits into clauses: "pan fry 3 minutes, steam 6 minutes", "fry it; or steam it".
_CLAUSE = re.compile(r"[,;:]\s|\s(?:or|but|then|while|whereas)\s", re.I)


def _bound_value(slot: Slot, unit: str | None, view, text: str, stems: list[str]) -> tuple[int, str | None]:  # noqa: ANN001
    """`(bound, value)`: the value read from the clause that holds most of the
    asked words the note's title does not already give ("steam" in a note
    titled Dumplings), else the sentence's first (L-chat-319)."""
    if slot.kind == "time" and not (getattr(view, "titled", False) and all(composer._holds(w, set(_norm(text)) | set(view.title_words)) for w in stems)):  # noqa: SLF001
        return 0, None  # a time counts from a titled note holding every asked word, not "Lunch with Sam at 1pm"
    head = set(view.title_words) | set(view.filed_words)
    asked = [w for w in stems if not composer._holds(w, head)] or stems  # noqa: SLF001
    best: tuple[int, str | None] = (-1, None)
    for clause in _CLAUSE.split(text):
        value = slot.read(clause, unit)
        bound = sum(composer._holds(w, set(_norm(clause))) for w in asked) if value else -1  # noqa: SLF001
        if bound > best[0]:
            best = (bound, value)
    return best if best[1] else (0, slot.read(text, unit))


def _slot_line(slot: Slot, value: str, view, s, today: date) -> str:  # noqa: ANN001
    """The value said once (L-chat-482): a pace as "Your 5 km took 27:40, 5:32 a km, on 15 November."; a
    title-less note, whose name is the sentence itself, as that sentence in the reader's words; else the
    value, the note and its line ("Your notes say 50 minutes, in Banana bread: ...")."""
    said = s.text.strip()
    day = composer_lists._day(view.written, today) if view.written else ""  # noqa: SLF001
    when = "" if composer_digest_words.is_a_step(said) else f" {day}" if day in ("today", "yesterday") else f" on {day}" if day else ""
    if pace := re.fullmatch(r"(.+?) in (\d{1,2}:\d{2}), (.+)", value) if slot.kind == "pace" else None:
        return f"Your {pace[1]} took {pace[2]}, {pace[3]}{',' if when else ''}{when}."
    if not getattr(view, "titled", False):
        return composer_subject.give_subject(realise.shift_person(said.rstrip(" .;:"))) + f"{when}."
    return f"Your notes say {value}, in {composer_lists._title(view)}: {said}"  # noqa: SLF001


def _value(out, slot: Slot, ask: Ask, views: list, today: date) -> bool:  # noqa: ANN001
    """The sentence of the notes that names the subject AND holds the slot's
    value; else the plain statement that none does, with the nearest note."""
    stems = _subject_stems(ask.subject)
    if not stems:
        return False
    held, near = [], []
    for view in views:
        for s in view.sentences:
            if s.kind in ("picture", "picture_text"):
                continue
            score = _score(view, s, stems)
            if not score:
                continue
            near.append((score, -view.rank, view, s))
            bound, value = _bound_value(slot, ask.unit, view, s.text, stems)
            fit = _weekday_fits(ask, view, s)
            if value and fit >= 0:
                held.append((score, bound, fit, -view.rank, view, s, value))
    if held and slot.plain:
        return False
    if held:
        *_key, view, s, value = max(held, key=lambda h: h[:4])
        line = _slot_line(slot, value, view, s, today)
        out.lines.append(line)
        composer_lists._cite(out, view, s, line)  # noqa: SLF001
        return True
    return _in_the_title(out, slot, ask, near, stems) or _say_missing(out, slot.noun.format(unit=ask.unit or ""), ask, near, stems)


def _in_the_title(out, slot: Slot, ask: Ask, near: list, stems: list[str]) -> bool:  # noqa: ANN001
    """"When does the car MOT expire", of a note whose title is "Car MOT expires 3 February 2027" and whose text gives no day."""
    if slot.kind == "time" or ask.day:
        return False
    for *_, view, s in sorted(near, key=lambda n: n[:2], reverse=True):
        title = composer_lists._title(view)  # noqa: SLF001
        value = slot.read(title, ask.unit) if all(composer._holds(w, set(view.title_words)) for w in stems) else None  # noqa: SLF001
        if value:
            line = f"Your notes say {value}: the note is called “{title.rstrip('.')}”."
            out.lines.append(line)
            composer_lists._cite(out, view, s, line)  # noqa: SLF001
            return True
    return False


#: A when with no day in it: a season, a part of the day, a habit.
_LOOSE_WHEN = lazy_compile(
    r"\b(?:(?:in|until|till|before|after|by|from|during|over|every|each|early|late)\s+(?:the\s+|early\s+|late\s+|second\s+|other\s+)*(?:spring|summer|autumn|fall|winter|frost|mornings?|evenings?|nights?|days?|weeks?|months?|years?|weekends?)"
    r"|(?:once|twice|daily|weekly|monthly|yearly)(?:\s+an?\s+(?:day|week|month|year))?)\b", re.I)


def _said_loosely(out, near: list) -> bool:  # noqa: ANN001
    """"Leave the cherry until summer", "feed it every day": the answer to when, though it names no day."""
    loose = [n for n in near if _LOOSE_WHEN.search(n[3].text)]
    if not loose:
        return False
    _score_, _rank, view, s = max(loose, key=lambda n: n[:2])
    line = f"{s.text.strip().rstrip('.')}, from your {composer_lists._title(view)} note."  # noqa: SLF001
    out.lines.append(line)
    composer_lists._cite(out, view, s, line)  # noqa: SLF001
    return True


def _the_owned_thing(ask: Ask):  # noqa: ANN202
    """"Jo's passport": the nearest is about the passport, not only about Jo (L-general-4666)."""
    owned = [w for w in ask.subject if not w.endswith(("'s", "\u2019s"))]
    return _subject_stems(owned) if len(owned) < len(ask.subject) else None


def _near_the_thing(near: list, subject: str, flat: str) -> list:
    """"leave for japan": a recipe that says "leave the rest chunky" is near the doing, not the thing."""
    named = _subject_stems(_flat(subject.split(), _AUX | _SELF)) if subject and len(subject.split()) < len(flat.split()) else []
    return [n for n in near if _score(n[2], n[3], named)] if named else near


def _nothing_near(out, subject: str, flat: str, stems: list[str], missing: str) -> bool:  # noqa: ANN001
    """No note is about it: said, with a way on (L-chat-1644)."""
    out.lines.append(f"I found no note about {re.sub(r'^my ', 'your ', subject or flat or stems[0])}, so I have no {missing} to give. Do you remember roughly when you wrote it?")
    return True


def _say_missing(out, missing: str, ask: Ask, near: list, stems: list[str]) -> bool:  # noqa: ANN001
    """No note holds the value: say so, with the nearest note when one names the thing, and the thing never its doing ("for bake lasagne", L-chat-478 and 620)."""
    if missing == "time":
        return False  # the ordinary answer words the line, and `composer_notime` says when it has no time
    written = " ".join(s.text for *_, s in near)  # the notes' own capitals, "Jo" and not "jo"
    if asked := _the_owned_thing(ask):
        about = [n for n in near if _score(n[2], n[3], asked)]
        near, out.held = about, bool(near) and not about  # a name the notes hold is the person's own: a miss is never "general knowledge"
    flat = " ".join(_flat(ask.subject, _AUX | _SELF))
    subject = composer_slot_words.thing(flat, written)
    near = _near_the_thing(near, subject, flat)
    if not near:
        return _nothing_near(out, subject, flat, stems, missing)
    #: "When does Priya swim" of "Priya swims on Mondays": the days are the when.
    if missing == "date" and composer_digest_cues.WhenCue._DAYS.search(max(near, key=lambda n: n[:2])[3].text):  # noqa: SLF001
        return False
    if missing == "date" and _said_loosely(out, near):
        return True
    _score_, _rank, view, s = max(near, key=lambda n: n[:2])
    #: "In two weeks", "tomorrow morning": the plain answer says the day it meant (`ai/day_pinned.py`).
    if missing == "date" and realise.says_when(s.text, view.written):
        return False
    what = f"{missing} for {subject}" if subject else missing
    line = f"Your notes do not say a {what}. The nearest is {composer_lists._title(view)}: {s.text.strip()}"  # noqa: SLF001
    out.lines.append(line)
    composer_lists._cite(out, view, s, line)  # noqa: SLF001
    return True


# --- how often, how old (audit 1029 C23) ----------------------------------------------------

#: What a note says when it gives a thing's start ("started on", "since",
#: "bought", "born"); the date in that sentence is the start date.
_START = frozenset({"start", "begin", "begun", "since", "born", "buy", "make", "create", "plant", "adopt", "found", "open", "join", "install", "build", "brew", "from"})
_ABOUT = frozenset({"write", "wrote", "written", "note", "post", "journal", "log", "about", "on", "mention", "talk", "think"})


def _filed_under(views: list, stems: list[str]) -> list:
    """The notes TITLED or TAGGED with every stem (the filing says what a note
    is about; a passing mention does not)."""
    return sorted((v for v in views if all(s in v.title_words or s in v.filed_words for s in stems)), key=lambda v: v.rank)


def _often(out, rest: list[str], views: list, today: date) -> bool:  # noqa: ANN001
    """"How often do I write about baking": the notes titled or tagged baking,
    counted, with the gap between them; a mention in another note is not one."""
    if rest[0] in ("mention", "mentioned"):
        return False  # a count of mentions: `composer_lists` counts them
    stems = _stems(" ".join(w for w in rest if w not in _ABOUT))
    if not stems:
        return False
    subject = " ".join(w for w in rest if w not in _ABOUT and w not in _FILLER)
    filed = _filed_under(views, stems)
    if not filed:
        if rest[0] not in _ABOUT:
            #: "how often do I water the garden" with no log filed under it:
            #: a sentence says how often ("Water every second day"), the
            #: ordinary answer's to find (2026-10-30 sweep).
            return False
        return _only_mentioned(out, views, stems, subject)
    out.lines.append(_often_line(filed, subject, today) + ":")
    for v in filed[:6]:
        first = next((x for x in v.sentences if x.kind in ("prose", "item", "task")), None)
        entry = f"- {composer_lists._title(v)}"  # noqa: SLF001
        out.lines.append(entry)
        if first is not None:
            composer_lists._cite(out, v, first, entry)  # noqa: SLF001
    return True


def _only_mentioned(out, views: list, stems: list[str], subject: str) -> bool:  # noqa: ANN001
    """No note is filed under the subject: say how many mention it, or False."""
    said = [v for v in views if all(composer._holds(s, set(v.words)) for s in stems)]  # noqa: SLF001
    if not said:
        return False
    out.lines.append(f"No note is titled or tagged {subject}; {realise.numbered(len(said), 'note')} only {'mentions' if len(said) == 1 else 'mention'} it in passing.")
    return True


def _often_line(filed: list, subject: str, today: date) -> str:
    """How many notes are filed under the subject, from when to when and how far apart."""
    days = sorted(v.written for v in filed if v.written)
    line = f"You have {realise.numbered(len(filed), 'note')} titled or tagged {subject}"
    if len(days) >= 2 and days[-1] > days[0]:
        gap = round((days[-1] - days[0]).days / (len(days) - 1))
        line += f", from {composer_lists._day(days[0], today)} to {composer_lists._day(days[-1], today)}"  # noqa: SLF001
        line += f", about one every {realise.numbered(max(gap, 1), 'day')}"
    return line


def _start_day(view, today: date) -> tuple[date, object] | None:  # noqa: ANN001
    """`(day, sentence)` of the earliest past day a sentence of the note gives
    as a start ("Started on 1 September")."""
    found = []
    for s in view.sentences:
        if not _START & set(_norm(s.text)):
            continue
        for day, at in composer_named_days._days_named(view, today, "past"):  # noqa: SLF001
            if s.start <= at < s.end:
                found.append((day, s))
    return min(found, key=lambda f: f[0]) if found else None


_WORD = lazy_compile(r"[\w'\u2019-]+")
_YEARS_OLD = re.compile(r"\b(?:\d{1,3}\s+years?\s+old|aged?\s+\d{1,3}|turned\s+\d{1,3}|turns\s+\d{1,3})\b", re.I)
_BIRTHDAY = re.compile(r"\b(?:birthday|born)\b", re.I)


def _as_written(raw: str, words: list[str]) -> str:
    """The subject as the person typed it when every word of it is capitalised ("Sara"), a name;
    "" for a thing ("my sourdough starter")."""
    typed = {w.lower(): w for w in _WORD.findall(raw)[1:]}
    got = [typed.get(w.strip("?.!,").lower(), "") for w in words]
    return " ".join(got) if got and all(g[:1].isupper() for g in got) else ""


def _age_of(out, name: str, named: list, today: date) -> bool:  # noqa: ANN001
    """"How old is Sara": a note that says her age, else that none does, with her birthday when one
    is written (round 3, R3-3: it was a thing "started", "its age")."""
    stems = _stems(name)
    mentioned = named
    named = [v for v in named if _title_holds(v, stems)]  # her own note, not a gift list that names her
    line = f"Your notes do not say how old {name} is."
    if _born_line(out, named, name, today):
        return True
    if _said_line(out, named, _YEARS_OLD, "") or _said_line(out, named, _BIRTHDAY, f"{line} "):
        return True
    out.lines.append(line)
    #: The denial is grounded in her note, or the route reads an ungrounded line as a miss and answers
    #: "general knowledge" over it (round 3 review).
    for view in (named or mentioned)[:1]:
        if first := next((x for x in view.sentences if x.kind in ("prose", "item", "task")), None):
            composer_lists._cite(out, view, first, line)  # noqa: SLF001
    return True


_BORN = lazy_compile(r"\b(?i:born)(?: in| on)? (?:(?P<d>\d{1,2}) )?(?:(?P<m>[A-Z][a-z]{2,8}) )?(?P<y>(?:19|20)\d\d)\b")
_MONTH_NUMBER = {name: n for n, name in enumerate(MONTHS, 1)}


def _born_line(out, views: list, name: str, today: date) -> bool:  # noqa: ANN001
    """"Born April 2019" is an age: whole years, today less the birth month (R9-10)."""
    for view in views:
        for s in view.sentences:
            found = _BORN.search(s.text)
            if not found:
                continue
            month = _MONTH_NUMBER.get(found.group("m") or "", 0)
            year = int(found.group("y"))
            years = today.year - year - (1 if month and (today.month, today.day) < (month, int(found.group("d") or 1)) else 0)
            if years < 0:
                continue
            out.lines.append(f"{name} is {years} (born {(found.group('m') + ' ') if month else ''}{year}).")
            composer_lists._cite(out, view, s, out.lines[-1])  # noqa: SLF001
            return True
    return False


def _said_line(out, views: list, pattern, lead: str) -> bool:  # noqa: ANN001
    """The first sentence of `views` that `pattern` finds, after `lead`, said and cited."""
    for view in views:
        if s := next((x for x in view.sentences if pattern.search(x.text)), None):
            out.lines.append(lead + (s.text if s.text.endswith((".", "!")) else f"{s.text}."))
            composer_lists._cite(out, view, s, out.lines[-1])  # noqa: SLF001
            return True
    return False


def _old(out, rest: list[str], views: list, today: date, raw: str = "") -> bool:  # noqa: ANN001
    """"How old is my sourdough starter": today less the start date the note
    gives; when it gives none, that is said."""
    stems = _stems(" ".join(rest))
    if not stems:
        return False
    named = composer_body.subject_first(composer_body._notes_named_by(views, set(stems)), stems)  # noqa: SLF001
    if not named:
        return False
    subject = " ".join(w for w in rest if w not in _FILLER)
    if name := _as_written(raw, [w for w in rest if w not in _FILLER]):
        return _age_of(out, name, named, today)
    for view in named:
        if got := _start_day(view, today):
            day, s = got
            n = (today - day).days
            line = f"Your {subject} is {realise.numbered(n, 'day')} old, started on {composer_lists._day(day, today)}"  # noqa: SLF001
            line += f", {realise.about_span(n)}." if n >= 60 else "."
            out.lines.append(line)
            composer_lists._cite(out, view, s, line)  # noqa: SLF001
            return True
    view = named[0]
    first = next((x for x in view.sentences if x.kind in ("prose", "item", "task")), None)
    line = f"Your notes do not say how long you have had your {subject}, so I cannot work out its age. The nearest is {composer_lists._title(view)}."  # noqa: SLF001
    out.lines.append(line)
    if first is not None:
        composer_lists._cite(out, view, first, line)  # noqa: SLF001
    return True


def answer(out, asked: str, views: list, today: date) -> bool:  # noqa: ANN001
    """Say the slot's answer, or that no note holds it; False when `asked` is
    not a slot question this module reads."""
    q = composer_lists._q(asked)  # noqa: SLF001
    if _pair_subject(q) is not None and _pair(out, q, views, today):
        return True
    flat = " ".join(q.lower().split()).rstrip("?.!")
    if composer_fit_asks.answer(out, flat, views) or _counted(out, q, views) or _named_left(out, flat, views, today) or _state(out, flat, views, today):
        return True
    if composer_covers.answer(out, q, views):
        return True
    tokens = composer_slot_words.tokens(q)
    shaped = _by_words(out, tokens, views, today, q)
    if shaped is not None:
        return shaped
    for pattern, say in ((_SINCE, _since), (_DID, _did), (_NEED_TO, _need_to), (_NEED, _left), (_LEFT, _left), (_STILL_ON, _left), (_IS_STILL, _is_still), (_IS_DONE, _is_done)):
        if m := pattern.match(q):
            return say(out, next((g for g in m.groups() if g), ""), views, today)
    return False


def _by_words(out, tokens: list[str], views: list, today: date, raw: str = "") -> bool | None:  # noqa: ANN001
    """A value slot's answer (True, or False when the slot cannot say), how
    often or how old; None when the words ask none of these."""
    if tokens and tokens[0] in ("what", "when", "how", "at"):
        for slot in SLOTS:
            if (ask := slot.ask(tokens)) is not None:
                return _value(out, slot, ask, views, today)
    return True if tokens[:1] == ["how"] and (_how(out, tokens, views, today, raw) or composer_table_rows.answer(out, tokens, views)) else None


def _how(out, tokens: list[str], views: list, today: date, raw: str = "") -> bool:  # noqa: ANN001
    """A doing counted from the lines that say it was done (audit 1030 Z23),
    how often the notes are filed under a subject, or how old a thing is."""
    if composer_how_often.answer(out, " ".join(tokens), views, today) or composer_doings.answer(out, " ".join(tokens), views, today):
        return True
    if len(tokens) > 4 and tokens[1] == "often" and tokens[2] in _AUX - {"should"} and tokens[3] in _SELF and _often(out, tokens[4:], views, today):
        return True
    return len(tokens) > 3 and tokens[1] == "old" and tokens[2] in ("is", "are", "was") and _old(out, tokens[3:], views, today, raw)
