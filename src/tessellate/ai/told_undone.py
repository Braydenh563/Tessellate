"""A message that takes a done job back: "I haven't returned the books after all", "oh wait, no I didn't", "put it back"
(L-chat-7963), and one that says an open job is not done yet.

`read` finds what was denied, `reopened` the jobs marked done that it is about: named in the message, or what the last
answers ticked when it only says "it". Said as a correction it opens the job at once, with Undo (`ai/one_tick.py`); said with
no sign that the tick was wrong it is asked first, and `ai/composer_offers.py` reads the yes."""

from __future__ import annotations

import re
from dataclasses import dataclass, replace

from sqlalchemy.orm import Session

from tessellate.ai import factgraph, open_jobs, promises_deeds, promises_read, told_done
from tessellate.core.listing import listed

INTENTS = frozenset({"told_undone"})
#: How many turns back "it" can lean on a tick.
_TURNS = 3

_SLIP = r"no|nope|nah|oops|whoops|wait|hang on|hold on|actually|my mistake|my bad|my fault|scratch that|i was wrong|i lied|that['’]?s wrong|that was wrong|not true|correction"
_LEAD = re.compile(rf"^(?:(?P<slip>{_SLIP})|sorry|oh|ah|um|hmm|well|but|so|ok|okay|and|look|right)\b[\s,.:;!-]*", re.I)
_IT = r"(?:it|that|this|them|those|these|both|all of (?:it|them)|that one|this one)"
#: "Put it back", "open it again", "mark them as not done": the order that goes with the denial, or stands alone.
_BACK = (
    rf"(?:(?:please|can you|could you|so|and|just|then) )*(?:(?:put|bring|add|move|set) {_IT} back(?: up)?(?: (?:on|onto|in|into|to) (?:my |the )?(?:to-?do )?(?:lists?|tasks|open|to-?dos?))?"
    rf"|(?:re-?open|un-?tick|un-?check|un-?mark) {_IT}|open {_IT} (?:again|back up)|(?:mark|set|flag) {_IT} (?:as |to |back to )?(?:not done|undone|open|to do|unfinished|not finished|still open))(?: again)?(?: please)?"
)
_ONLY_BACK = re.compile(rf"^{_BACK}$", re.I)
_TAIL = re.compile(
    rf"(?:^|[\s,.;:!-]+)(?:(?P<slip>after all|actually|in the end|my mistake|my bad|{_BACK})|yet|today|yesterday|either|so far|at all|though|sorry|still)$", re.I)
_NOT = r"(?:have ?n['’]?t|have not|had ?n['’]?t|did ?n['’]?t|did not|never|have yet to|did not manage to|did ?n['’]?t manage to|forgot to|have still to|still (?:need|have) to|still (?:need|have) got to)"
#: "I have not called the vet", "still haven't paid the plumber", "forgot to buy stamps", "no I didn't".
_MINE = re.compile(rf"^(?:(?:i|we)(?:['’]ve)? )?(?:(?:still|just|also|really|actually) )*(?P<not>{_NOT})(?: (?:yet|actually|even|really|get round to|get around to))*(?: (?P<rest>[^?]+))?$", re.I)
#: "The stamps aren't bought", "that's not done", "the passport has not been renewed", "not done".
_STATE = re.compile(
    r"^(?:(?P<rest>[^,.;:?]+?)(?:(?: is| are| was| were| has| have| did|['’]s|['’]re)(?: not|n['’]?t)|(?: is|are|was|were|has|have)n['’]?t))?(?:^not)?(?: (?:been|actually|really|even|all))*"
    r" (?P<verb>[a-z]+(?: (?:off|out|up|back))?)$", re.I)
#: "The vet still needs calling", "the form still needs to be sent".
_NEEDS = re.compile(r"^(?P<rest>[^,.;:?]+?) (?:still )?needs? (?:to be )?(?P<verb>[a-z]+(?:ing|ed)|done|sent|paid|bought|sold)$", re.I)
_BARE = re.compile(rf"^(?:(?:done|do|did|finish(?:ed)?|got(?:ten)? (?:to|round to|around to)|managed) ?)?(?:{_IT})?$", re.I)


@dataclass(frozen=True)
class Denial:
    """What a message says is not done: the deed, or None for "it", with the plain verb if one was said, whether it is said
    as a correction, and whether it asks for the job back ("put it back", "after all")."""

    deed: told_done.Deed | None
    verb: str
    slip: bool
    order: bool = False


def read(text: str) -> Denial | None:
    """What the message says is not done, or None for one that says nothing of the kind."""
    said, slip = " ".join((text or "").split()).rstrip(" .!"), False
    if "?" in said or len(said.split()) > 30:
        return None
    if _ONLY_BACK.match(said):
        return Denial(None, "", True, True)
    while found := _LEAD.match(said):
        said, slip = said[found.end():], slip or bool(found["slip"])
        if _ONLY_BACK.match(said):
            return Denial(None, "", True, True)
    order = False
    while found := _TAIL.search(said):
        said, slip = said[:found.start()], slip or bool(found["slip"])
        order = order or bool(found["slip"])
    denial = _denial(said, slip, text)
    return denial and replace(denial, order=order)


def _denial(said: str, slip: bool, text: str) -> Denial | None:
    """The denial in what is left once the words before and after it are read off."""
    if mine := _MINE.match(said):
        return _denied(mine["rest"] or "", slip)
    #: "Not done" alone is as likely an answer to something else, so it takes a sign that a tick was wrong.
    state = _NEEDS.match(said) or _STATE.match(said)
    if state is None or not (state["rest"] or slip):
        return None
    verb = told_done.plain_verb(re.sub(r"ing$", "ed", state["verb"], flags=re.I))
    thing = state["rest"] or "it"
    if not verb:
        return None
    if re.fullmatch(_IT, thing, re.I):
        return Denial(None, "" if verb == "do" else verb, slip)
    deed = told_done.made(verb, thing, text)
    return Denial(deed, verb, slip) if deed else None


def _denied(rest: str, slip: bool) -> Denial | None:
    if _BARE.match(rest.strip()):
        return Denial(None, "", slip)
    verb, thing = promises_deeds.longest(rest.casefold())
    deed = told_done.made(verb.removesuffix("ing"), thing, rest)
    if deed:
        return Denial(deed, verb, slip)
    return Denial(None, verb, slip) if re.fullmatch(_IT, thing.strip(), re.I) else None


def not_yet(session: Session, denial: Denial, title) -> dict | None:  # noqa: ANN001
    """The one open job the message says is not done, or None."""
    mine = _of(session, denial.deed, title, done=False) if denial.deed else []
    return mine[0] if len(mine) == 1 else None


def reopened(session: Session, denial: Denial, history: list[dict] | None, title) -> list[dict]:  # noqa: ANN001
    """The jobs marked done that the message says are not."""
    if denial.deed:
        return _of(session, denial.deed, title, done=True)
    #: A bare "no I didn't" answers the turn just before it; an order or "after all" can lean further back.
    reach = _TURNS if denial.order else 1
    named = next((names for turn in reversed((history or [])[-reach:]) if (names := ticked_in(str((turn or {}).get("answer") or "")))), [])
    jobs = marked_done(session, named, title)
    return [j for j in jobs if told_done.same_doing(denial.verb, j)] if denial.verb else jobs


def _of(session: Session, deed: told_done.Deed, title, *, done: bool) -> list[dict]:  # noqa: ANN001
    from tessellate.ai import task_acts

    items = (*task_acts.open_items(session, title, done), *open_jobs.of_plans(session, deed.words, title, done, verb=deed.verb))
    return open_jobs.joined([i for i in items if told_done.settled(deed, i)])


_TICKED = re.compile(r"\b(?:ticked off|marked) (?P<names>“[^”]+”(?:(?:,? and |, )“[^”]+”)*)", re.I)
_NAME = re.compile(r"“([^”]+)”")


def ticked_in(answer: str) -> list[str]:
    """The jobs an answer says it ticked off: "I have ticked off “tent” and “torch”."."""
    found = _TICKED.search(answer)
    return _NAME.findall(found["names"]) if found else []


def marked_done(session: Session, names: list[str], title) -> list[dict]:  # noqa: ANN001
    """The jobs marked done that go by these names, in the order they are named."""
    from tessellate.ai import task_acts

    if not names:
        return []
    items = task_acts.open_items(session, title, True)
    found = []
    for name in names:
        short = name.casefold().rstrip(".…")
        about = promises_read.words_of(open_jobs.verb_and_words(short)[1] and " ".join(short.split()[1:]) or short)
        mine = [i for i in (*items, *open_jobs.of_plans(session, about, title, True)) if i["text"].casefold().rstrip(".").startswith(short)]
        found += [i for i in open_jobs.joined(mine)[:1] if i not in found]
    return found


def asked_first(denial: Denial, jobs: list[dict]) -> bool:
    """Whether to ask before the job is opened: several fit, or nothing in the message says that the tick was wrong."""
    return len(jobs) > 1 or not (denial.slip or denial.deed is None)


def offer(jobs: list[dict]) -> tuple[str, list[str]]:
    """What is asked before a job marked done is opened again, and the buttons. `composer_offers` reads the last sentence."""
    if len(jobs) == 1:
        return f"{told_done.named(jobs[0])} is marked done. Open it again?", ["Open it again"]
    shown = jobs[:told_done.MOST - 1]
    lines = "\n".join(f"{n}. {told_done.named(j)}" for n, j in enumerate(shown, 1))
    return f"These are marked done:\n\n{lines}\n\nWhich one is still to do?", [*(f"The {told_done.place(n)}" for n in range(1, len(shown) + 1)), "All of them"]


def label(jobs: list[dict]) -> str:
    """The card's own words, as an untick has them (`task_acts.plan_uncomplete`)."""
    return f"Mark {_names(jobs)} not done"


def _names(jobs: list[dict]) -> str:
    return listed([f"“{j['text'].strip().rstrip('.')}”" for j in jobs])


def plan(session: Session, parsed: dict, c: dict) -> dict:
    """The card for a yes to `offer`: the jobs it named, or the ones `only` picks, open again."""
    from tessellate.ai import task_acts

    jobs = marked_done(session, parsed["names"], lambda note: c["note_title"](note.content or ""))
    if parsed.get("only"):
        jobs = told_done.picked(jobs, parsed["only"])
        if not jobs:
            return {"line": "Which one? Say its number or a word from it, like “the first”."}
    if not jobs:
        return {"line": "That is open already."}
    return {"line": f"{label(jobs)}.", "card": c["card"](label(jobs), task_acts.done_steps(jobs, done=False))}


def still_open(job: dict) -> tuple[str, list[str]]:
    """What is said to a job told as not done: that it stands, and a reminder for it unless it is one."""
    plain = job["text"].strip().rstrip(".")
    asks = [] if job["kind"] == "reminder" or len(plain) > 60 else [f"Remind me {_as_reminder(job, plain)} tomorrow at 9am"]
    return f"No harm done, it is still open: {told_done.named(job)}.", asks


#: Doings a list names that `promises_deeds` has no kind for.
_CHORES = frozenset(
    "renew defrost descale iron mow hoover vacuum dust sweep scrub declutter recycle unpack empty polish sew glue sand trim prune weed groom download reset"
    " bleed service assemble refill restock declare claim insure donate research edit revise practise practice memorise marinate thaw rsvp congratulate"
    " unsubscribe switch scan laminate frame store lock".split())
_A_NAME = re.compile(r"^(?:the|a|an|my|our|your|his|her|their|some|any|this|that|\d+)\b|^\S+['’]s?\b", re.I)


def _as_reminder(job: dict, plain: str) -> str:
    """"to call the vet", or "about the tent" of a job that names a thing and no doing."""
    first, _, rest = plain.partition(" ")
    verb = first.casefold()
    if not (job["kind"] in ("promise", "plan") or rest and (verb in _CHORES or promises_deeds.is_known(verb) or factgraph.is_verb(verb)) or _A_NAME.match(rest) and not _A_NAME.match(plain)):
        return f"about {plain}" if _A_NAME.match(plain) else f"about the {plain[:1].lower()}{plain[1:]}"
    to = f" to {job['who']}" if job.get("who") and promises_deeds.kind(promises_deeds.longest(plain.casefold())[0]) in ("hand", "back") else ""
    return f"to {plain[:1].lower()}{plain[1:]}{to}"
