"""A message that says a job is done: "I called the vet", "the passport is renewed", "bought stamps and posted the form"
(L-chat-7963).

`deeds` reads what was done out of the words, `matches` finds the open jobs that would settle (`ai/open_jobs.py`: a tick
box, a promise, a plan, a reminder), and `offer` asks "Mark it done?". Nothing is ticked before the yes, which
`ai/composer_offers.py` reads and `plan` turns into the same steps "tick off the vet" has. A question, a denial, a wish
and a thing still ahead are not things done."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from sqlalchemy.orm import Session

from tessellate.ai import activity, open_jobs, promises, promises_deeds, promises_read
from tessellate.ai.query_kinds import KINDS
from tessellate.core import lazyre
from tessellate.core.calendar_words import PLACES_IN_LIST
from tessellate.core.listing import listed
from tessellate.core.sentence_end import NOT_ABBREVIATED

INTENTS = frozenset({"told_done"})
#: What one message is asked about at most.
MOST = 4

_LEAD = re.compile(
    r"^(?:(?:btw|by the way|oh|ok|okay|so|well|also|and|then|update|fyi|yay|phew|right|hey|hi|atlas|good news|finally|at last|just|already|now|today|yesterday|this morning|this afternoon|"
    r"just so you know|quick update|guess what|all right|alright)\b[\s,:!.]*)+", re.I)
_NOT_DONE = re.compile(
    r"\?|\b(?:not|never|no|forgot|forget|didn['’]?t|haven['’]?t|hasn['’]?t|isn['’]?t|wasn['’]?t|aren['’]?t|weren['’]?t|couldn['’]?t|can['’]?t|won['’]?t|don['’]?t|almost|nearly|half|tried|should|could|would|will|"
    r"going to|need to|have to|want to|wish|if|when|wanted|supposed|about to|to be|did i|have i|yet|still)\b", re.I)
_MINE = re.compile(r"^(?:i|we)(?:['’]ve| have|['’]m| am|['’]re| are)?(?: (?:just|now|finally|already|also|both|all|actually|even|managed to|went and))* (?P<verb>[a-z'’]+)\b(?P<rest>.*)$", re.I)
_BARE = re.compile(r"^(?P<verb>[a-z]+)\b(?P<rest>.*)$", re.I)
_BY_NOW = r"(?: (?:all|now|finally|already|both|been|just))*"
_DONE_WORDS = "done|finished|complete|completed|sorted|sorted out|dealt with|taken care of|handled|over|ticked off|crossed off|out of the way|off my list"
#: "The passport is renewed", "passport: done", "boiler fixed", "got the car serviced".
_STATE = re.compile(rf"^(?:the |my |our )?(?P<rest>[^,.;:]+?)(?:(?: is| are|['’]s| was| were| has| have| got| gets?){_BY_NOW}|\s*[:,-]|(?= (?:done|sorted|finished)$)) (?P<verb>{_DONE_WORDS}|[a-z]+)$", re.I)
#: "Stamps bought", "car service booked".
_ENDS_VERB = re.compile(r"^(?P<rest>(?:\S+ ){0,3}\S+) (?P<verb>bought|booked|paid|sent|called|rung|renewed|posted|returned|fixed|ordered|cancelled|collected)$", re.I)
_GOT = re.compile(rf"^(?:(?:i|we)(?:['’]ve| have)? )?(?:just |finally )?(?:got|had) (?P<rest>.+?) (?P<verb>{_DONE_WORDS}|[a-z]+ed)$", re.I)
_WITH = re.compile(r"^(?:(?:i|we)(?:['’]m|['’]re| am| are)? )?(?:all |now |finally )*(?:done|finished|through) with (?P<rest>.+)$", re.I)
_IS_DONE = re.compile(rf"^(?:{_DONE_WORDS})$", re.I)
_ENDS_DONE = re.compile(r"[\s,:-]+(?:(?:and |it's |that's )*(?:all )?done|at last|finally|already|too|as well|just now|today|this morning|this afternoon|tonight|yesterday|last night|earlier)$", re.I)
#: What a sentence goes on to say about the deed is no part of what it was.
_GOES_ON = re.compile(r"(?:,| -| –)? (?:and|but|so|because|since|which|who|where|while|then) (?:(?:it|she|he|they|there|we|i|is|was|will|now)\b|(?:the|that|my|his|her) [^,.;]*?\b(?:is|was|are|were|has|had|said|will|went|came|looks?|looked|seems?|works?)\b).*$", re.I)
_NEXT = lazyre.lazy_compile(r"\s*(?:[.;!\n]+" + NOT_ABBREVIATED + r"|,(?: and)?|\band\b|&|\bthen\b)\s*", re.I)
#: Past forms `promises_deeds` has no kind for, in the plain form a job is put in.
_WENT = {"went": "go", "been": "go", "saw": "see", "seen": "see", "had": "have", "met": "meet", "ran": "run", "ate": "eat", "swam": "swim", "began": "begin", "chose": "choose", "sold": "sell", "caught": "catch",
         "finished": "do", "completed": "do", "sorted": "do", "handled": "do"}
#: Kinds of deed that end a job, so one that ends none here is worth saying so; "I told my sister" is just told.
_JOBS = frozenset({"hand", "back", "take", "call", "book", "buy", "pay", "fix", "done"})
_OFFERS = {1: "it", 2: "both"}


@dataclass(frozen=True)
class Deed:
    """One thing a message says was done: its plain verb and the stems of what it was done to."""

    verb: str
    words: frozenset[str]
    said: str = field(default="", compare=False)


_ASKS = re.compile(
    r"^(?:what|which|who|whom|whose|where|when|why|how|are|is|was|were|do|does|has|have you|can|show|list|find|tell|remind|search|any|got any(?:thing)?|anything|all|everything|"
    #: "Did the washing" is a thing done and "did Tom pay" is asked.
    r"did (?!the|my|our|some|all|a|an|both|that|this)\w+)\b", re.I)
#: A past verb and a thing with no "I" and no article: as likely words to look for.
_BARE_ONLY = re.compile(r"^(?:paid|sent|\w+ed) \w+(?: \w+)?$", re.I)


#: "I finished everything on my list" is held against the list itself (`composer_checklist`).
_WHOLE_LIST = re.compile(r"^(?:i(?:['’]ve| have)? )?(?:finished|completed|done|ticked off|crossed off) (?:everything|all|it all|the (?:whole )?list)\b(?:.*\b(?:lists?|items|tasks))?[\s.!]*$", re.I)


def _asks_for_a_set(sentence: str) -> bool:
    """"Finished reminders as a table", "completed goals from last month": a kind of row by its plural and no "the" is looked for."""
    if _WHOLE_LIST.match(sentence):
        return True
    found = re.match(r"^\w+ (\w+)\b", sentence.casefold())
    return bool(found) and (found[1] in ("tasks", "jobs") or any(found[1] == kind.many or found[1] in kind.called and found[1].endswith("s") for kind in KINDS.values()))


def _verb(word: str, *, mine: bool = True) -> str:
    """The plain form of a word that says something was done, or "" for one that does not. "Set up a meeting" is an order,
    and "I set up a meeting" (`mine`) is not."""
    low = word.casefold()
    if low == "complete" and not mine:
        return ""  # "Complete all overdue reminders" is an order; "the form is complete" is told
    if _IS_DONE.match(low):
        return "do"
    if low in _WENT:
        return _WENT[low]
    plain = promises_deeds.base(low)
    return plain if plain != low or mine and low in ("read", "set", "put", "let") else ""


def _deed(clause: str) -> Deed | None:
    """What one clause says was done. "Bought stamps" and "the stamps are bought" are one deed."""
    said = clause.strip(" .!")
    clause = _ENDS_DONE.sub("", _GOES_ON.sub("", said)) if len(said.split()) > 2 else said
    ended = clause != said and bool(re.search(r"\bdone$", said, re.I))
    if found := _WITH.match(clause):
        return _made("do", found["rest"], said)
    if (found := _GOT.match(clause)) and _verb(found["verb"]):
        return _made(_verb(found["verb"]), found["rest"], said)
    for form in (_MINE, _BARE):
        found = form.match(clause)
        if found and (verb := _verb(found["verb"], mine=form is _MINE)) and found["rest"].strip():
            #: "Dropped off the keys", "gave back the lamp": the little word is the verb's.
            whole, rest = promises_deeds.longest(f"{found['verb'].casefold()} {found['rest'].strip()}")
            return _made(whole if " " in whole else verb, rest, said)
    found = _STATE.match(clause) or _ENDS_VERB.match(clause)
    if found and (verb := _verb(found["verb"])):
        return _made(verb, found["rest"], said)
    return _made("do", clause, said) if ended else None


def _made(verb: str, rest: str, said: str) -> Deed | None:
    words = promises_read.words_of(rest)
    return Deed(verb, words, said) if words else None


def _of_sentence(sentence: str) -> tuple[Deed | None, list[Deed]]:
    """A sentence as one deed, and as the several it lists. A list keeps its verb: "bought stamps and milk" is two; and
    "salt and pepper" may be one, so both readings are given unless a second verb is said."""
    parts = [p for p in _NEXT.split(_GOES_ON.sub("", sentence)) if p]
    split: list[Deed] = []
    own = 0
    for part in parts:
        deed = _deed(part)
        own += deed is not None
        if deed is None and split and len(part.split()) <= 4:
            deed = _made(split[-1].verb, part, part)
        if deed is not None:
            split.append(deed)
    return (_deed(sentence) if own < 2 else None), split


#: "I called Dr. Osei" is one sentence.
_STOP = lazyre.lazy_compile(r"(?<=[.!?;\n])" + NOT_ABBREVIATED + r"\s*")


def _told(text: str) -> list[str]:
    """The sentences that say something of the past, without what opens them. "Mark buy milk done" asks for the tick."""
    from tessellate.ai import task_acts

    if task_acts.read_complete(text or "") or task_acts.read_uncomplete(text or ""):
        return []
    kept = (_LEAD.sub("", s.strip()) for s in _STOP.split(text or ""))
    #: "Stuff done today" asks what was done, as `activity` reads it.
    return [s for s in kept if s and not _ASKS.match(s) and not activity.GENERIC_DOING.match(s) and not _asks_for_a_set(s) and len(s.split()) <= 40 and not _NOT_DONE.search(_GOES_ON.sub("", s))]


def deeds(text: str) -> list[Deed]:
    """Every thing the message says was done, in order."""
    return [d for s in _told(text) for d in (lambda whole, split: split or [d for d in (whole,) if d])(*_of_sentence(s))]


def settled(deed: Deed, job: dict) -> bool:
    """Whether the deed is the job: the same kind of doing, to the same thing."""
    verb, words = open_jobs.verb_and_words(job["text"])
    named = promises_read.words_of(job.get("full") or job["text"])
    verbs = job.get("deeds") or {verb}
    first = promises_read.words_of(verb)
    if first and first <= deed.words:  # "Passport", "Dentist at 3": the job names its thing and no verb
        words, verbs = named, {""}
    thing = (named if job.get("full") else words).difference(*map(promises_read.words_of, verbs))
    if not thing or not (deed.words <= thing or thing <= deed.words):
        return False
    #: Less said than the job names ("I called mum", of the party) is it by the same kind of deed; "I bought a car" is not
    #: "book the car service".
    if deed.words < thing and "do" not in (deed.verb, *verbs) and promises_deeds.kind(deed.verb) not in map(promises_deeds.kind, verbs):
        return False
    return any(not v or promises_deeds.settles(deed.verb, v) or promises_deeds.kind(deed.verb) == promises_deeds.kind(v) for v in verbs)


def matches(session: Session, text: str, title, done: bool = False) -> tuple[list[dict], bool]:  # noqa: ANN001
    """The open jobs these words settle (or with `done` those marked done already), and whether each of the things said is
    one job (then a yes means all of them)."""
    read = [_of_sentence(s) for s in _told(text)]
    if not any(whole or split for whole, split in read):
        return _theirs(session, text, done), True
    from tessellate.ai import task_acts

    items = task_acts.open_items(session, title, done)

    def of(deed: Deed) -> tuple[list[dict], bool]:
        mine = open_jobs.joined([i for i in (*items, *open_jobs.of_plans(session, deed.words, title, done, verb=deed.verb)) if settled(deed, i)])
        #: "Call the vet about Biscuit" over "call the vet" when that is what was said.
        close = [i for i in mine if open_jobs.verb_and_words(i["text"])[1] == deed.words]
        return (close, True) if len(close) == 1 else (mine, False)

    found: list[dict] = []
    clear = True
    for whole, split in read:
        mine, exact = of(whole) if whole else ([], False)
        for jobs in [mine] if exact or mine and len(split) < 2 else [of(deed)[0] for deed in split]:
            clear = clear and len(jobs) <= 1
            found += [i for i in jobs if i not in found]
    theirs = _theirs(session, text, done)
    return open_jobs.joined(found) + theirs, clear


def _theirs(session: Session, text: str, done: bool) -> list[dict]:
    """What somebody promised and the message says they have done: "Priya sent me the budget"."""
    said = list(dict.fromkeys(p for s in _told(text) for p in (s, *_NEXT.split(s)) if p))
    #: A question says nothing was done, and the ledger is read again after every save (1 s at 5,000 notes).
    if not said:
        return []
    found = []
    for job in open_jobs.of_promises(session, done, side=promises.THEIRS):
        who = job["who"].casefold()
        for sentence in said:
            rest = sentence[len(who):] if sentence.casefold().startswith(f"{who} ") else ""
            deed = _MINE.match(f"i{rest}") if rest else None
            if deed and (verb := _verb(deed["verb"])) and (made := _made(*promises_deeds.longest(f"{verb} {deed['rest'].strip()}"), sentence)) and settled(made, job):
                found.append(job)
                break
    return found


def ends_a_job(text: str) -> bool:
    """Whether the message is only a thing done of the kind a to-do list holds ("I called my sister"); "fixed costs" and
    "paid invoices" are looked for."""
    said = deeds(text)
    #: "Did the export fix ship" and "did the washing" read alike: one no open job settles is taken as asked.
    if re.match(r"did\b", _LEAD.sub("", text.strip()), re.I):
        return False
    whole = re.match(r"^\S+ (?:the|my|our|a|an|that)\b", _LEAD.sub("", text.strip()), re.I) or not _BARE_ONLY.match(_LEAD.sub("", text.strip()))
    return len(said) == 1 and len(text.split()) <= 12 and bool(whole) and promises_deeds.kind(said[0].verb) in _JOBS


#: "I have not called the vet yet", "still haven't paid the plumber", "I forgot to buy stamps".
_DENIED = re.compile(
    r"^(?:sorry,? |no,? |oh |oops,? )*(?:(?:i|we) )?(?:still |just |also )*(?:(?:have ?n['’]?t|have not|did ?n['’]?t|did not|never|have yet to|did not manage to|did ?n['’]?t manage to|forgot to|have still to)(?: (?:yet|actually|get round to|get around to|even))*) "
    r"(?P<rest>[^?]+?)(?:,? (?:yet|today|yesterday|either|after all|in the end|so far))*[.!]*$", re.I)


def not_yet(session: Session, text: str, title) -> dict | None:  # noqa: ANN001
    """The one open job a message says is not done yet, or None."""
    found = _DENIED.match(" ".join((text or "").split()))
    if not found:
        return None
    from tessellate.ai import task_acts

    verb, rest = promises_deeds.longest(found["rest"].casefold())
    deed = _made(verb.removesuffix("ing"), rest, text)
    if deed is None:
        return None
    items = (*task_acts.open_items(session, title), *open_jobs.of_plans(session, deed.words, title, verb=deed.verb))
    mine = open_jobs.joined([i for i in items if settled(deed, i)])
    return mine[0] if len(mine) == 1 else None


def still_open(job: dict) -> tuple[str, list[str]]:
    """What is said to a job told as not done: that it stands, and a reminder for it unless it is one."""
    plain = job["text"].strip().rstrip(".")
    to = f" to {job['who']}" if job.get("who") and promises_deeds.kind(promises_deeds.longest(plain.casefold())[0]) in ("hand", "back") else ""
    asks = [] if job["kind"] == "reminder" or len(plain) > 60 else [f"Remind me to {plain[:1].lower()}{plain[1:]}{to} tomorrow at 9am"]
    return f"No harm done, it is still open: {_named(job)}.", asks


NONE_OPEN = "Thanks for telling me. No open job in your notes is about that. Save it as a note?"


def already(jobs: list[dict]) -> str:
    """What is said to a job told as done that is marked done."""
    return f"{listed([_named(j) for j in jobs[:MOST]])} {'is' if len(jobs) == 1 else 'are'} marked done already."


def _named(job: dict) -> str:
    """The job in its own words, linked to its note, and where it is when its note has another name."""
    text = job["text"].strip().rstrip(".")
    short = text if len(text) <= 70 else text[:69].rstrip(" ,;.") + "…"
    if job["kind"] == "reminder":
        return f"“{short}” ({job['where']})"
    inside = short.casefold().rstrip("…") in job["where"].casefold() or job["where"].removeprefix("in ").casefold() in text.casefold() or job["kind"] == "plan" and "…" in job["where"]
    #: A title that only says the job again places nothing: "“return the ladder” (in I promised Lena I'd return the ladder)".
    again = len(words := promises_read.words_of(job["where"]) - {"promised", "promise"}) > 1 and words <= promises_read.words_of(text)
    return f"[“{short}”](#/notes/{job['id']})" + ("" if again or inside and job["kind"] != "promise" else f" ({job['where']})")


#: The button under "Save it as a note?": pressed, it is the sentence a typed yes stands for.
SAVE = "Save it as a note"
BOTH = "Mark it done and save the note"


def offer(jobs: list[dict], clear: bool, text: str) -> tuple[str, list[str]]:
    """What Chat says to a job told as done, and its buttons. The last sentence is the offer `composer_offers` reads."""
    if len(jobs) == 1:
        more = len(text.split()) > 12
        return f"{_named(jobs[0])} is still open. Mark it done?", ["Mark it done", BOTH if more else SAVE]
    shown = jobs[:MOST]
    lines = "\n".join(f"{n}. {_named(j)}" for n, j in enumerate(shown, 1))
    if clear and len(jobs) <= MOST:
        many = _OFFERS.get(len(jobs), "them all")
        return f"These are still open:\n\n{lines}\n\nMark {many} done?", [f"Mark {many} done", *(f"Only the {_place(n)}" for n in range(1, len(shown) + 1))][:MOST]
    left = f"\n\nAnd {len(jobs) - MOST} more like it." if len(jobs) > MOST else ""
    return f"More than one open job fits that:\n\n{lines}{left}\n\nWhich one is done?", [f"The {_place(n)}" for n in range(1, len(shown) + 1)]


def _place(n: int) -> str:
    return ("first", "second", "third", "fourth")[n - 1]


_ALL = re.compile(r"\b(?:both|all|them all|every ?one|each|everything)\b", re.I)
_BUT = re.compile(r"\b(?:not|except|without|apart from|(?:all|both|everything|every ?one) but)\b", re.I)


def picked(jobs: list[dict], only: str) -> list[dict]:
    """"The second", "just the vet one", "all but the first": the jobs those words pick of the ones that were listed."""
    low = re.sub(r"^(?:but )?(?P<x>(?:only|just) .+?),? (?:and )?not\b.*$", r"\g<x>", only.casefold())
    words = promises_read.words_of(low)
    at = _places(jobs, low) or {i for i, j in enumerate(jobs) if words and words & promises_read.words_of(f"{j['text']} {j['where']}")}
    if _BUT.search(low):
        return [j for i, j in enumerate(jobs) if i not in at] if at else []
    return jobs if not at and _ALL.search(low) else [j for i, j in enumerate(jobs) if i in at]


def _places(jobs: list[dict], low: str) -> set[int]:
    """The places in the list that "the first", "the last" and "2" name."""
    at = {n - 1 if n > 0 else len(jobs) - 1 for w, n in PLACES_IN_LIST.items() if re.search(rf"\b{re.escape(w)}\b", low)}
    at |= {int(n) - 1 for n in re.findall(r"\b([1-9])\b", low)}
    return {i for i in at if 0 <= i < len(jobs)}


def plan(session: Session, parsed: dict, c: dict) -> dict:
    """The card for a yes to `offer`: every job, or the ones `only` picks, marked done; with `note`, the words kept too."""
    from tessellate.ai import task_acts

    jobs, _ = matches(session, parsed["content"], lambda note: c["note_title"](note.content or ""))
    jobs = jobs[:MOST]
    if not jobs:
        return {"line": "That is done already."}
    if parsed.get("only"):
        jobs = picked(jobs, parsed["only"])
        if not jobs:
            return {"line": "Which one? Say its number or a word from it, like “the first”."}
    steps = task_acts.done_steps(jobs)
    names = [f"“{j['text'].rstrip('.')}”" for j in jobs]
    label = f"Mark {listed(names)} done"
    if parsed.get("note"):
        steps.append({"name": "create_note", "arguments": {"content": parsed["content"]}})
        label += " and keep what you wrote as a note"
    return {"line": f"{label}.", "card": c["card"](label, steps)}
