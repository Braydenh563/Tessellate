"""Ask reads the reminders (audit 2 G3): "do I have any reminders today",
"did I pay the phone bill", "what bills are due" were searched as words in the
notes, which hold none of them.

Three asks, each answered only when a reminder answers it (else None, and the
notes' readers go on): the count and list ("do I have any reminders today",
"are there any overdue reminders"), the doing ("did I pay the phone bill": a
ticked reminder is a yes, an open one is "not yet" with its due time), and
the kind of thing that is due ("what bills are due"). The count is
`due_summary`'s, the one rule every surface shares. Nothing here acts: it only
reads, so there is nothing to confirm.
"""

from __future__ import annotations

import re
from datetime import date, datetime

from tessellate.ai import clock_words, composer_done, composer_plan, due_summary, realise, study
from tessellate.ai.composer_study import Ctx, Reply
from tessellate.core import request_words

#: Every part opens with its own word, so the match is linear. Any date words after "reminders"
#: are read by `composer_plan.window` (the one reader), not here.
_HAVE = re.compile(
    rf"^{request_words.LIST_LEAD}(?:do i have|have i got|are there|is there|what|which|show me|list)?"
    r"(?: (?:any|some|my|the|all|open|overdue|due|pending|outstanding))* reminders?"
    r"(?: (?:do i have|have i got|are there|are (?:open|overdue|due|pending|outstanding)|do i have set|left|set))?"
    r"(?P<rest>(?: \w+){0,3})\W*$", re.I)
_DID = re.compile(rf"^{request_words.LIST_LEAD}(?:did|have|has) i (?:already |ever |yet )?(?P<rest>\w+\s+.+?)(?:\s+yet)?\W*$", re.I)
_KIND = re.compile(rf"^{request_words.LIST_LEAD}(?:what|which) (?P<kind>\w+(?:\s\w+)?) (?:are|is|do i have|have i got) (?:due|overdue|open|outstanding|coming up|left|pending)\W*$", re.I)
#: Words that name no kind of reminder: those asks belong to the agenda and the lists.
_GENERIC = frozenset({"things", "thing", "tasks", "task", "items", "item", "reminders", "reminder", "stuff", "bits", "jobs", "deadlines", "notes", "todos"})


#: The open reminders listed when none is due today; more than this are counted.
_COMING = 5


def _open(ctx: Ctx) -> list[dict]:
    rows = [r for r in ctx.reminders if isinstance(r.get("due_at"), datetime) and not r.get("done")]
    return sorted(rows, key=lambda r: r["due_at"])


def _day_said(due: datetime, today: date) -> str:
    gap = (due.date() - today).days
    when = {0: "today", 1: "tomorrow", -1: "yesterday"}.get(gap) or realise.say_day(due.date())
    return f"{when} at {clock_words.clock_time(due)}"


def _line(r: dict, today: date) -> str:
    due = r["due_at"]
    late = ", overdue" if due.date() < today else ""
    return f"- {str(r.get('text') or '').strip()} ({_day_said(due, today)}{late})"


def _count(n: int, noun: str) -> str:
    return realise.count_noun(n, noun).capitalize()


def _due_in(win):  # noqa: ANN001, ANN202
    """"due in the next seven days", never "due the next seven days" (L-chat-484)."""
    return (win[0], win[1], f"in {win[2]}") if win and win[2].startswith("the ") else win


def _shown(rows: list[dict], today: date, text: str, win) -> tuple[list[dict], str] | None:  # noqa: ANN001
    """The reminders a "do I have any reminders ..." asks for, and the sentence's head."""
    gap = lambda r: (r["due_at"].date() - today).days  # noqa: E731
    if re.search(r"\boverdue\b", text, re.I):
        shown = [r for r in rows if gap(r) < 0]
        return shown, (f"{_count(len(shown), 'reminder')} overdue." if shown else "Nothing is overdue.")
    if win and win[0] > today:
        shown = [r for r in rows if win[0] <= r["due_at"].date() <= win[1]]
        return shown, (f"{_count(len(shown), 'reminder')} due {win[2]}." if shown else f"Nothing is due {win[2]}.")
    if win and win[1] > today:
        shown = [r for r in rows if r["due_at"].date() <= win[1]]
        return shown, (f"{_count(len(shown), 'reminder')} due {win[2]} or overdue." if shown else f"Nothing is due {win[2]}.")
    return None


def _every(rows: list[dict], today: date, now: datetime) -> tuple[list[dict], str] | None:
    """"what reminders do I have", no day named: all of them, the total first and the ones due
    or late counted in it ("You have seven open reminders: one due today, two overdue and four
    later."), so the list and "how many reminders" say one number (L-chat-484). None when every
    open one is due by today, which the day's own head says."""
    later = sum(1 for r in rows if r["due_at"].date() > today)
    due = due_summary.say(due_summary.of(rows, now)).lower()
    if not later or not due:
        return None
    return rows, f"You have {realise.count_noun(len(rows), 'open reminder')}: {due} and {realise.count_word(later)} later."


def _due_by_today(rows: list[dict], today: date, now: datetime) -> tuple[list[dict], str]:
    """The reminders due by today and their head; with none due, every open one is named while
    they are few, else the next few and a count (the caller caps `rows` at `_COMING`)."""
    shown = [r for r in rows if r["due_at"].date() <= today]
    if shown:
        return shown, f"You have {due_summary.say(due_summary.of(rows, now)).lower()}."
    if not rows:
        return [], "You have no open reminders."
    first = f"“{str(rows[0].get('text') or '').strip()}”, {_day_said(rows[0]['due_at'], today)}"
    head = f"Nothing is due today. The next is {first}." if len(rows) == 1 else f"Nothing is due today. You have {len(rows)} open reminders, the next is {first}."
    return rows, head


def _have(ctx: Ctx, found: re.Match) -> Reply | None:
    today = ctx.now.date()
    win = composer_plan.window(found.string, today)
    if found.group("rest").strip() and win is None:
        return None  # "reminders about the boiler" is a search, not a count
    rows = _open(ctx)
    cap = 10
    got = _shown(rows, today, found.string, _due_in(win)) or (_every(rows, today, ctx.now) if win is None else None)
    if got is None:
        got = _due_by_today(rows, today, ctx.now)
        cap = cap if got[0] is not rows else _COMING
    shown, head = got
    more = [f"and {len(shown) - cap} more."] if len(shown) > cap else []
    #: A count with nothing in it goes on to the weeks ahead, not the statistics chips (F5).
    return Reply("\n".join([head, *([""] + [_line(r, today) for r in shown[:cap]] + more if shown else [])]), asks=[] if shown else composer_plan.AHEAD_CHIPS)


def _matching(ctx: Ctx, wanted: set[str], verbs: frozenset[str] = frozenset()) -> list[dict]:
    """Reminders (done or open) whose words hold every stem asked; with `verbs`, one of them too."""
    out = []
    for r in ctx.reminders:
        have = set(study.content_stems(str(r.get("text") or "")))
        if wanted and wanted <= have and (not verbs or verbs & have):
            out.append(r)
    return out


def _did(ctx: Ctx, found: re.Match) -> Reply | None:
    words = found.group("rest").split()
    if len(words) < 2:
        return None
    wanted = set(study.content_stems(" ".join(words[1:])))
    verbs = composer_done._verb_forms(words[0])  # noqa: SLF001
    mine = _matching(ctx, wanted, verbs)
    if not mine:
        return None
    today = ctx.now.date()
    ticked = [r for r in mine if r.get("done")]
    if ticked:
        return Reply(f"Yes: your reminder “{str(ticked[0].get('text') or '').strip()}” is ticked off.")
    soonest = min((r for r in mine if isinstance(r.get("due_at"), datetime)), key=lambda r: r["due_at"], default=None)
    if soonest is None:
        return None
    due = soonest["due_at"]
    was = "was due" if due.date() < today or (due.date() == today and due.replace(tzinfo=None) <= ctx.now.replace(tzinfo=None)) else "is due"
    return Reply(f"Not yet: your reminder “{str(soonest.get('text') or '').strip()}” is still open and {was} {_day_said(due, today)}.")


def _kind(ctx: Ctx, found: re.Match) -> Reply | None:
    kind = found.group("kind").lower().split()
    if kind[-1] in _GENERIC:
        return None
    mine = [r for r in _matching(ctx, set(study.content_stems(" ".join(kind)))) if not r.get("done") and isinstance(r.get("due_at"), datetime)]
    if not mine:
        return None
    today = ctx.now.date()
    mine.sort(key=lambda r: r["due_at"])
    head = f"{_count(len(mine), 'open reminder')} on that:"
    return Reply("\n".join([head, "", *realise.capped([_line(r, today) for r in mine], 10)]))


#: "when is the dentist reminder", "what time is my reminder to call mum": one reminder asked for by name.
_WHEN_NAMED = re.compile(
    rf"^{request_words.LIST_LEAD}(?:when|what (?:time|day|date))(?:'s| is| was) (?:(?:the|my|that) )?(?:(?P<a>\w[\w' -]*?) reminder(?: (?:set|due))?(?: (?:for|on|at))?|reminder (?:to|about|for|on) (?:the |my )?(?P<b>\w.*?))\W*$", re.I)
#: "did I set a reminder for the dentist", "do I have a reminder about rent", "is there a reminder to call mum".
_SET_NAMED = re.compile(
    rf"^{request_words.LIST_LEAD}(?:did i (?:already )?(?:set|make|add|create|put in)|have i (?:already )?(?:set|made|added|created|got)|do i (?:already )?have|is there) (?:a|an|my|the) reminder (?:set )?(?:to|about|for|on) (?:the |my )?(?P<b>\w.*?)\W*$", re.I)
#: "the next reminder", "my first reminder" name none: the records reader's.
_ANY_ONE = frozenset({"next", "first", "last", "latest", "newest", "oldest", "earliest", "soonest", "other", "new", "recent"})


def _words_of(reminder: dict) -> str:
    return str(reminder.get("text") or "").strip()


def _opened(yes: str, line: str) -> str:
    """`line` after its "Yes: ", or as a sentence of its own."""
    return f"{yes}{line}" if yes else f"{line[:1].upper()}{line[1:]}"


def asks_for_one(typed: str) -> bool:
    """"Did I set a reminder for the dentist": whether one named reminder is asked after, not a list of them."""
    return _SET_NAMED.match(" ".join(str(typed or "").split())) is not None


def _named(ctx: Ctx, asked: str, yes: str) -> Reply | None:
    """The reminder those words name and when it is due; None when none is, except that "did I set one" is told no."""
    if asked.lower().split()[-1] in _ANY_ONE or composer_plan.window(asked, ctx.now.date()):
        return None
    mine = _matching(ctx, set(study.content_stems(asked)))
    today = ctx.now.date()
    waiting = sorted((r for r in mine if not r.get("done") and isinstance(r.get("due_at"), datetime)), key=lambda r: r["due_at"])
    if len(waiting) == 1:
        due = waiting[0]["due_at"]
        verb = "was" if due.replace(tzinfo=None) <= ctx.now.replace(tzinfo=None) else "is"
        return Reply(_opened(yes, f"your reminder “{_words_of(waiting[0])}” {verb} due {_day_said(due, today)}."))
    if waiting:
        return Reply("\n".join([f"{_count(len(waiting), 'open reminder')} on that:", "", *realise.capped([_line(r, today) for r in waiting], 10)]))
    if mine:
        return Reply(_opened(yes, f"your reminder “{_words_of(mine[0])}” is ticked off."))
    return Reply(f"No, there is no reminder about {asked}.") if yes else None


def answer(ctx: Ctx) -> Reply | None:
    """A reply when a reminder answers the question, else None."""
    text = " ".join((ctx.asked or ctx.question or "").split())
    if not text or len(text) > 120 or not ctx.reminders:
        return None
    if found := _HAVE.match(text):
        return _have(ctx, found)
    if found := _WHEN_NAMED.match(text):
        return _named(ctx, (found["a"] or found["b"]).strip(), "")
    if found := _SET_NAMED.match(text):
        return _named(ctx, found["b"].strip(), "Yes: ")
    if found := _DID.match(text):
        return _did(ctx, found)
    if found := _KIND.match(text):
        return _kind(ctx, found)
    return None
