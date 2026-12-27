"""A message that calls a job off: "not doing the long run tomorrow, knee is dodgy", "cancel the dentist, not going", "the
review got called off" (L-chat-7963).

`read` finds the thing, `jobs` the reminder or tick box it is. Nothing goes before a yes: a reminder that repeats is skipped
this once, unless the message says for good, and one that does not is taken off, with Undo. `ai/composer_offers.py` reads
the yes. A job already named as a row ("cancel the dentist reminder") is `ai/task_acts.py`'s."""

from __future__ import annotations

import re
from dataclasses import dataclass

from sqlalchemy.orm import Session

from tessellate.ai import open_jobs, plain_typing, promises_read, told_done, told_near, told_undone, told_whose

INTENTS = frozenset({"told_off"})
SKIP, OFF, GOOD, WHICH = "Skip this one?", "Take it off your list?", "Take it off for good?", "Which one is off?"

_LEAD = re.compile(r"^(?:(?:btw|by the way|oh|ok|okay|so|well|also|and|sorry|hey|hi|update|ugh|argh|damn|right|look|actually|sadly|unfortunately|looks like|i think|please|can you|could you|just)\b[\s,:!.-]*)+", re.I)
_ME = r"(?:(?:i|we)(?:['’]m| am|['’]re| are|['’]ve| have)? )?(?:just |now )?"
#: "Not doing X", "I won't make it to X", "skipping X", "giving X a miss", "bailed on X".
_MINE = re.compile(
    rf"^{_ME}(?:not (?:doing|going (?:to|for|on)|making(?: it to)?|attending|running|having|up (?:for|to))|(?:won['’]t|can['’]?t|can ?not|will not)(?: be)? (?:doing|do|make|making|going|go|attend|get)(?: it)?(?: to| for| on)?"
    r"|skip(?:ping|ped)?|cancel(?:l?ing|l?ed)?|call(?:ing|ed) off|call off|scrap(?:ping|ped)?|drop(?:ping|ped)?|ditch(?:ing|ed)?|bail(?:ing|ed)? on|pull(?:ing|ed)? out of|forget(?: about)?) (?P<thing>.+)$", re.I)
_A_MISS = re.compile(rf"^{_ME}(?:giv(?:e|ing) (?P<thing>.+?) a miss|call(?:ing|ed)? (?P<other>.+?) off)$", re.I)
#: "The dentist is cancelled", "the review got called off", "the run is off".
_STATE = re.compile(r"^(?P<thing>[^,.;:]+?)(?:['’]s| is| are| was| were| has| have| got)(?: just| now| all| both)*(?: been| got)? (?:cancell?ed|called off|scrapped|off|not happening|no longer (?:happening|on))$", re.I)
#: Why, and what else is said once the thing is named.
_WHY = re.compile(r"\s*(?:[,;:.!]| - | – |\b(?:because|since|cos|cause|as (?:i|my|the|we)|so (?:i|we|that)|but|due to|if|and)\b).*$", re.I)
_WHEN = re.compile(
    r"\s+(?:(?:on |this |next |for )*(?:today|tonight|tomorrow|now|(?:mon|tues|wednes|thurs|fri|satur|sun)day|week|weekend|month|time|once|morning|afternoon|evening)|after all|in the end|anyway|at all|either|then)$", re.I)
_WHOSE_DAY = re.compile(r"^(?:(?:today|tonight|tomorrow|this week|(?:mon|tues|wednes|thurs|fri|satur|sun)day)['’]?s?|this week['’]s) ", re.I)
_FOR_GOOD = re.compile(r"\b(?:any ?more|for good|ever again|altogether|entirely|all together|from now on)\b", re.I)
#: Put off is not called off, and an "if" or a question decides nothing.
_NOT_YET = re.compile(r"\?|\b(?:yet|until|till|before|unless|without|instead of)\b|^(?:what|should|shall|would|could|do|does|did|is|are|can i|if|how|why|when|remind|don['’]?t)\b", re.I)


@dataclass(frozen=True)
class CallOff:
    """What a message calls off: the stems of its name, whether for good, and whether it is told to go ("skip the plants")
    and not only said to be off ("the landlord has cancelled")."""

    words: frozenset[str]
    for_good: bool
    order: bool = False
    #: The thing as said, with whose it is.
    thing: str = ""


#: "Skip", "cancel" and "forget about" are said of a job by its thing alone.
_ORDER = re.compile(rf"^{_ME}(?:skip|cancel|call|scrap|drop|ditch|bail|forget|giv)", re.I)
#: Doings that are the thing itself: "the run is off" is "go for a run", and never "email the running club".
_ATTENDS = frozenset("go attend do have meet see visit join run play watch host be start".split())
#: What a job says after its name: "Long run, 14 km", "Dentist at 3", "Portfolio review for the designer role".
_DETAIL = re.compile(r"\s*(?:[,;:(]|\s[-–]\s|\b(?:at|on|for|with|by|from|before|after|about|in|every|until|this|next)\b|\d).*$", re.I)
#: "Dentist appointment" goes by "the dentist".
_OCCASION = re.compile(r" (?:appointment|appt|session|class|lesson|meeting|visit|check-?up|booking|trip|practice|event)s?$", re.I)


def read(text: str) -> CallOff | None:
    from tessellate.ai import task_acts

    said = " ".join(plain_typing.spelled(text or "").split()).rstrip(" .!")
    if len(said.split()) > 30 or _NOT_YET.search(said) or task_acts.read_cancel(text or ""):
        return None
    said = _LEAD.sub("", said)
    for_good = bool(_FOR_GOOD.search(said))
    clause = _ends(_WHY.sub("", _FOR_GOOD.sub("", said)))
    found = _A_MISS.match(clause) or _STATE.match(clause) or _MINE.match(clause)
    if not found:
        return None
    thing = next(filter(None, found.groupdict().values()), "")
    name = told_near.without_kind(_WHOSE_DAY.sub("", re.sub(r"^(?:the|my|our) ", "", _ends(thing), flags=re.I)))
    words = promises_read.words_of(name)
    return CallOff(frozenset(words), for_good, bool(_ORDER.match(clause)), name) if words else None


def _ends(said: str) -> str:
    said = " ".join(said.split())
    while (shorter := _WHEN.sub("", said)) != said:
        said = shorter
    return said


def jobs(session: Session, off: CallOff, title) -> list[dict]:  # noqa: ANN001
    """The reminders and tick boxes the message is about. A job that is itself to cancel something is done by it."""
    from tessellate.ai import task_acts

    rows = [i for i in task_acts.open_items(session, title) if i["kind"] in ("reminder", "checklist") and open_jobs.verb_and_words(i["text"])[0] != "cancel"]
    found = told_near.about(off.words, [i for i in rows if _is_it(off, i["text"]) and not (told_whose.someone_elses(off.thing, i) or told_whose.narrower(off.thing, i, occasion=True))])
    return found if len(found) < told_done.MOST else []


def _is_it(off: CallOff, text: str) -> bool:
    """Whether what is off is the job itself, and not a thing the job is only about: the bus is not "renew the bus pass",
    and the landlord is not "email the landlord"."""
    name = " ".join(_DETAIL.sub("", text).split())
    verb, rest = open_jobs.verb_and_words(name)
    if rest and told_undone.names_doing(name) and verb not in _ATTENDS:
        said = told_near.shared(promises_read.words_of(verb), {"text": " ".join(off.words)})[0] > 0
        return said and _has_last(off, name) or off.order and rest <= off.words
    return _has_last(off, name)


def _has_last(off: CallOff, name: str) -> bool:
    """Whether the message has the word the name ends on, which says what the thing is: "run" of "long run"."""
    last = (_OCCASION.sub("", name).split() or [""])[-1]
    return told_near.shared(promises_read.words_of(last), {"text": " ".join(off.words)})[0] > 0


def offer(found: list[dict], off: CallOff) -> tuple[str, list[str]]:
    """What is asked before a job goes, and the buttons."""
    if len(found) > 1:
        lines = "\n".join(f"{n}. {told_done.named(j)}" for n, j in enumerate(found, 1))
        return f"These are open:\n\n{lines}\n\n{WHICH}", [f"The {told_done.place(n)}" for n in range(1, len(found) + 1)]
    job = found[0]
    if not job.get("repeats"):
        return f"{told_done.named(job)} is still open. {OFF}", [OFF.rstrip("?")]
    chips = [SKIP.rstrip("?"), GOOD.rstrip("?")]
    return f"{told_done.named(job)} repeats. {GOOD if off.for_good else SKIP}", chips[::-1] if off.for_good else chips


def plan(session: Session, parsed: dict, c: dict) -> dict:
    """The card for a yes to `offer`: the job skipped this once, or off the list."""
    from tessellate.ai import task_acts

    found = _by_name(task_acts.open_items(session, lambda note: c["note_title"](note.content or "")), parsed["names"])
    if parsed.get("only"):
        found = told_done.picked(found, parsed["only"])
        if not found:
            return {"line": "Which one? Say its number or a word from it, like “the first”."}
    if not found:
        return {"line": "That is off your list already."}
    skipped = [i for i in found if i.get("repeats") and parsed.get("how") != "off"]
    gone = [i for i in found if i not in skipped]
    said = [f"skip {_names(skipped)} this time"] * bool(skipped) + [f"cancel {_names(gone)}"] * bool(gone)
    label = " and ".join(said)
    steps = [{"name": "complete_reminder", "arguments": {"reminder_id": i["id"], "done": True, "skip": True}} for i in skipped]
    label = label[:1].upper() + label[1:]
    return {"line": f"{label}.", "card": c["card"](label, [*steps, *task_acts.removed_steps(gone)])}


def _by_name(items: list[dict], names: list[str]) -> list[dict]:
    """The first reminder or tick box that goes by each name, which an answer may have cut short."""
    rows = [i for i in items if i["kind"] in ("reminder", "checklist")]
    found = (next((i for i in rows if i["text"].casefold().rstrip(".").startswith(n.casefold().rstrip(".…"))), None) for n in names)
    return [i for i in found if i]


def _names(found: list[dict]) -> str:
    from tessellate.core.listing import listed

    return listed([f"“{j['text'].strip().rstrip('.')}”" for j in found])
