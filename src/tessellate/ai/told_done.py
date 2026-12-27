"""A message that says a job is done: "I called the vet", "the passport is renewed", "bought stamps and posted the form"
(L-chat-7963).

`deeds` reads what was done out of the words, `matches` finds the open jobs that would settle (`ai/open_jobs.py`: a tick
box, a promise, a plan, a reminder), and `offer` asks "Mark it done?". Nothing is ticked before the yes, which
`ai/composer_offers.py` reads and `plan` turns into the same steps "tick off the vet" has. A question, a denial, a wish
and a thing still ahead are not things done; "I haven't after all" is `ai/told_undone.py`."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from sqlalchemy.orm import Session

from tessellate.ai import activity, open_jobs, plain_typing, promises, promises_deeds, promises_read, told_near, told_whose
from tessellate.ai.query_kinds import KINDS
from tessellate.core.calendar_words import PLACES_IN_LIST
from tessellate.core.listing import listed
from tessellate.core.sentence_end import SENTENCE_END

INTENTS = frozenset({"told_done"})
#: What one message is asked about at most.
MOST = 4

_LEAD = re.compile(
    r"^(?:(?:btw|by the way|oh|ok|okay|so|well|also|and|then|update|fyi|yay|phew|right|hey|hi|atlas|good news|finally|at last|just|already|now|today|yesterday|this morning|this afternoon|"
    r"just so you know|quick update|guess what|all right|alright)\b[\s,:!.]*)+", re.I)
_NOT_DONE = re.compile(
    r"\?|\b(?:not|never|no|forgot|forget|didn['’]?t|haven['’]?t|hasn['’]?t|isn['’]?t|wasn['’]?t|aren['’]?t|weren['’]?t|couldn['’]?t|can['’]?t|won['’]?t|don['’]?t|almost|nearly|half(?=[ -](?:done|finished|way|of|\w+ed)\b)|tried|should|could|would|will|"
    r"going to|need to|have to|want to|wish|if|when|wanted|supposed|about to|to be|did i|have i|yet|still)\b", re.I)
_MINE = re.compile(r"^(?:i|we)(?:['’]ve| have|['’]m| am|['’]re| are)?(?: (?:just|now|finally|already|also|both|all|actually|even|managed to|went and))* (?P<verb>[a-z'’]+)\b(?P<rest>.*)$", re.I)
_BARE = re.compile(r"^(?P<verb>[a-z]+)\b(?P<rest>.*)$", re.I)
_BY_NOW = r"(?: (?:all|now|finally|already|both|been|just))*"
_DONE_WORDS = "done|finished|complete|completed|sorted|sorted out|dealt with|taken care of|handled|over|ticked off|crossed off|out of the way|off my list|all set"
#: "The passport is renewed", "passport: done", "boiler fixed", "got the car serviced".
_STATE = re.compile(rf"^(?:the |my |our )?(?P<rest>[^,.;:]+?)(?:(?: is| are|['’]s| was| were| has| have| got| gets?){_BY_NOW}|\s*[:,-]|(?= (?:done|sorted|finished)$)) (?P<verb>{_DONE_WORDS}|[a-z]+)$", re.I)
#: "Stamps bought", "car service booked".
_ENDS_VERB = re.compile(r"^(?P<rest>(?:\S+ ){0,3}\S+) (?P<verb>bought|booked|paid|sent|called|rung|renewed|posted|returned|fixed|ordered|cancelled|collected)$", re.I)
_GOT = re.compile(rf"^(?:(?:i|we)(?:['’]ve| have)? )?(?:just |finally )?(?:got|had) (?P<rest>.+?) (?P<verb>{_DONE_WORDS}|[a-z]+ed)$", re.I)
_WITH = re.compile(r"^(?:(?:i|we)(?:['’]m|['’]re| am| are)? )?(?:all |now |finally )*(?:done|finished|through) with (?P<rest>.+)$", re.I)
#: "The bibs are ready for race day", "the bags are packed": ready is done.
_READY = re.compile(r"^(?:the |my |our )?(?P<rest>[^,.;:]+?)(?: is| are|['’]s)(?: all| now| finally| both)* ready(?: (?:for|to) .+)?$", re.I)
#: "Take the launch email reminder off, already done it": the order and why it can go.
_OFF = re.compile(
    r"^(?:(?:please|you can|can you|could you) )*(?:take|cross|tick|strike|remove|delete|clear|scrap|drop) (?P<rest>.+?)(?: off(?: (?:my|the|your) [\w-]+(?: list)?)?)?[\s,.:-]+(?:(?:because|since|as|cos) )?(?:(?:i|we|it|that)(?:['’](?:ve|s))?"
    r"(?: (?:is|has been|have))? )?(?:already |just |all )*(?:done|did|finished|sorted|sent|bought|paid|made|\w+ed)(?: (?:it|that|them|this|already|now|yesterday|today))*$", re.I)
#: "Sam rang the boiler people for me": somebody else did it.
_FOR_ME = re.compile(r"^(?:my )?[a-z]+ (?P<did>(?:has |have |just |finally |already )*[a-z]+ .+?) for (?:me|us)$", re.I)
_IS_DONE = re.compile(rf"^(?:{_DONE_WORDS})$", re.I)
_ENDS_DONE = re.compile(
    r"[\s,:-]+(?:so (?:that|it)(?:['’]s| is) (?:all )?(?:done|sorted|finished|dealt with)|btw|by the way|lol|haha|phew|over (?:lunch|dinner|coffee)|at (?:lunch|dinner|breakfast|work|school|the weekend)|on the way(?: \w+)?|on my way \w+|"
    r"(?:before|after) (?:work|school|lunch|dinner)|in person|(?:on |last )(?:mon|tues|wednes|thurs|fri|satur|sun)day|last week|this week|(?:and |it's |that's )*(?:all )?done|at last|finally|already|too|as well|just now|today|this morning|this afternoon|tonight|yesterday|last night|earlier)$", re.I)
#: What a sentence goes on to say about the deed is no part of what it was.
_GOES_ON = re.compile(r"(?:,| -| –)? (?:and|but|so|because|since|which|who|where|while|then) (?:(?:it|she|he|they|there|we|i|is|was|will|now)\b|(?:the|that|my|his|her) [^,.;]*?\b(?:is|was|are|were|has|had|said|will|went|came|looks?|looked|seems?|works?)\b).*$", re.I)
_NEXT = re.compile(r"\s*(?:[.;!\n]+|,(?: and)?|\band\b|&|\bthen\b)\s*", re.I)
#: Past forms `promises_deeds` has no kind for, in the plain form a job is put in.
_WENT = {"went": "go", "been": "go", "saw": "see", "seen": "see", "had": "have", "met": "meet", "ran": "run", "ate": "eat", "swam": "swim", "began": "begin", "chose": "choose", "sold": "sell", "caught": "catch",
         "finished": "do", "completed": "do", "sorted": "do", "handled": "do"}
#: Kinds of deed that end a job, so one that ends none here is worth saying so; "I told my sister" is just told.
_JOBS = frozenset({"hand", "back", "take", "call", "book", "buy", "pay", "fix", "done"})
_OFFERS = {1: "it", 2: "both"}


#: The verb of a thing that is said to be ready: it settles any job, and is no job told by itself ("dinner is ready").
READY = "sort out"


@dataclass(frozen=True)
class Deed:
    """One thing a message says was done: its plain verb and the stems of what it was done to."""

    verb: str
    words: frozenset[str]
    said: str = field(default="", compare=False)
    #: What it was done to, as said: "almond milk".
    thing: str = field(default="", compare=False)


_ASKS = re.compile(
    r"^(?:what|which|who|whom|whose|where|when|why|how|are|is|was|were|do|does|has|have you|can|show|list|find|tell|remind|search|get|let['’]?s|make sure|any|got any(?:thing)?|anything|all|everything|"
    #: "Did the washing" is a thing done and "did Tom pay" is asked.
    r"did (?!(?:the|my|our|some|all|a|an|another|both|that|this)\b)\w+)\b", re.I)
#: A past verb and a thing with no "I" and no article: as likely words to look for.
_BARE_ONLY = re.compile(r"^(?:paid|sent|\w+ed) \w+(?: \w+)?$", re.I)


#: "I finished everything on my list" is held against the list itself (`composer_checklist`).
_WHOLE_LIST = re.compile(r"^(?:i(?:['’]ve| have)? )?(?:finished|completed|done|ticked off|crossed off) (?:everything|all|it all|the (?:whole )?list)\b(?:.*\b(?:lists?|items|tasks))?[\s.!]*$", re.I)


#: "Did the plumber cancel" asks; "did the washing" tells.
_DID_THEY = re.compile(
    r"^did (?:the|my|our|a|an|that|this|another|both|some|all) (?:[\w'’-]+ ){1,4}?(?:cancel|call|ring|phone|reply|answer|respond|come|confirm|arrive|show|turn up|text|email|write|send|ship|deliver|get back|happen|start|finish|land|leave|go|agree)"
    r"(?: (?:yet|today|tonight|tomorrow|yesterday|back|up|at all|in the end|after all|then|on time))*[\s.!]*$", re.I)


def _asks_for_a_set(sentence: str) -> bool:
    """"Finished reminders as a table", "completed goals from last month": a kind of row by its plural and no "the" is looked for."""
    if _WHOLE_LIST.match(sentence):
        return True
    found = re.match(r"^\w+ (\w+)\b", sentence.casefold())
    return bool(found) and (found[1] in ("tasks", "jobs") or any(found[1] == kind.many or found[1] in kind.called and found[1].endswith("s") for kind in KINDS.values()))


def plain_verb(word: str, *, mine: bool = True) -> str:
    """The plain form of a word that says something was done, or "" for one that does not. "Set up a meeting" is an order,
    and "I set up a meeting" (`mine`) is not."""
    low = word.casefold()
    if low == "complete" and not mine:
        return ""  # "Complete all overdue reminders" is an order; "the form is complete" is told
    if _IS_DONE.match(low):
        return "" if low == "complete" and not mine else "do"  # "complete all overdue reminders" is an order too
    if low in _WENT:
        return _WENT[low]
    plain = promises_deeds.base(low)
    return plain if plain != low or mine and low in ("read", "set", "put", "let") else ""


def _without_ends(said: str) -> str:
    """The deed alone, without what it goes on to and when and where it was."""
    if len(said.split()) <= 2:
        return said
    clause = _GOES_ON.sub("", said)
    while len(clause.split()) > 2 and (shorter := _ENDS_DONE.sub("", clause)) != clause:
        clause = shorter
    return clause


#: "The plumber came": somebody or something that was waited for.
_CAME = re.compile(r"^(?:the|my|our) (?P<rest>[\w'’-]+(?: [\w'’-]+)?)(?: has)? (?:came|arrived|turned up|showed up)(?: round| over)?$", re.I)
ARRIVE = "arrive"
#: The job that waits for it: "the plumber is coming to fix the sink".
_DUE = re.compile(r"^(?:the |my |our )?(?P<who>[\w'’-]+(?: [\w'’-]+)?)(?: is|['’]s| will be)? (?:coming|due|arriving|comes|arrives|visiting)\b", re.I)


def _deed(clause: str) -> Deed | None:
    """What one clause says was done. "Bought stamps" and "the stamps are bought" are one deed."""
    said = clause.strip(" .!")
    clause = _without_ends(said)
    if found := _FOR_ME.match(clause):
        clause = f"i {found['did']}"
    ended = clause != said and bool(re.search(r"\bdone$", said, re.I))
    if found := _CAME.match(clause):
        return made(ARRIVE, found["rest"], said)
    if found := _READY.match(clause) or _WITH.match(clause):
        return made(READY if found.re is _READY else "do", found["rest"], said)
    if deed := _by_verb(_GOT.match(clause), said):
        return deed
    for form in (_MINE, _BARE):
        found = form.match(clause)
        if found and found["rest"].strip() and (verb := plain_verb(found["verb"], mine=form is _MINE)):
            return _did(verb, found, said)
    return _by_verb(_STATE.match(clause) or _ENDS_VERB.match(clause), said) or (made("do", clause, said) if ended else None)


def _by_verb(found: re.Match | None, said: str) -> Deed | None:
    verb = plain_verb(found["verb"]) if found else ""
    return made(verb, found["rest"], said) if verb else None


def _did(verb: str, found: re.Match, said: str) -> Deed | None:
    """"Dropped off the keys", "gave back the lamp": the little word is the verb's."""
    whole, rest = promises_deeds.longest(f"{found['verb'].casefold()} {found['rest'].strip()}")
    return made(whole if " " in whole else verb, rest, said)


def made(verb: str, rest: str, said: str) -> Deed | None:
    words = promises_read.words_of(rest)
    return Deed(verb, words, said, rest) if words else None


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
            deed = made(split[-1].verb, part, part)
        if deed is not None:
            split.append(deed)
    return (_deed(sentence) if own < 2 else None), split


def _pieces(sentence: str) -> list[str]:
    """A sentence, or the parts of one that runs on for forty words or ends by asking something: "fed the starter, anyway
    what else is left" tells the first."""
    said, _ = split_question(sentence)
    return re.split(r",\s+", said) if len(said.split()) > _RUNS_ON else [said]


_RUNS_ON = 40
_ASKS_AFTER = re.compile(r"(?:^|[,;.!]?\s+)(?:(?:anyway|anyways|so|now|and|ok|okay|right)[\s,]+)*(?P<q>what(?:['’]s| is| else| should| do)\b[^,.;]*?\b(?:left|next|to do|open|else|due|now)\b[^,.;]*)\??$", re.I)


def split_question(text: str) -> tuple[str, str]:
    """What a message tells, and the question on the jobs it ends with: ("fed the starter", "What else is left?")."""
    found = _ASKS_AFTER.search(text)
    if not found or not text[: found.start()].strip():
        return text, ""
    asked = found["q"].strip()
    return text[: found.start()].rstrip(" ,"), f"{asked[:1].upper()}{asked[1:]}?"


#: "Watered myself instead of the allotment": what comes after it is what was not done.
_INSTEAD = re.compile(r"[\s,]+(?:instead of|rather than|except(?: for)?|apart from|but not) [^.!;\n]*", re.I)


def _is_told(s: str) -> bool:
    """A sentence that tells: not one that asks, looks for a set, runs on or takes it back."""
    return bool(s and not _ASKS.match(s) and not _DID_THEY.match(s) and not activity.GENERIC_DOING.match(s) and not _asks_for_a_set(s) and len(s.split()) <= _RUNS_ON and not _NOT_DONE.search(_GOES_ON.sub("", s)))


def _told(text: str) -> list[str]:
    """The sentences that say something of the past, without what opens them. "Mark buy milk done" asks for the tick."""
    from tessellate.ai import task_acts

    if task_acts.read_complete(text or "") or task_acts.read_uncomplete(text or ""):
        return []
    kept = (_LEAD.sub("", piece.strip()) for s in re.split(SENTENCE_END + r"\s+|(?<=[;\n])\s*", _INSTEAD.sub("", plain_typing.spelled(text or ""))) for piece in _pieces(s))
    #: "Stuff done today" asks what was done, as `activity` reads it.
    return [s for s in kept if _is_told(s)]


def deeds(text: str) -> list[Deed]:
    """Every thing the message says was done, in order."""
    return [d for s in _told(text) for d in (lambda whole, split: split or [d for d in (whole,) if d])(*_of_sentence(s))]


def settled(deed: Deed, job: dict) -> bool:
    """Whether the deed is the job: the same kind of doing, to the same thing, whole (`ai/told_whose.py`)."""
    if deed.verb == ARRIVE and (due := _DUE.match(job["text"])) and promises_read.words_of(due["who"]) == deed.words:
        return True
    said = told_whose.whole_of(deed.said, deed.thing)
    return not told_whose.someone_elses(said, job) and told_whose.same_thing(deed.thing, job) and _alike(deed, job)


def _says_too_little(deed: Deed, job: dict, thing, verbs) -> bool:  # noqa: ANN001
    """Less said than the job names ("I called mum", of the party) is it by the same kind of deed; "I bought a car" is not
    "book the car service", and a promise's person alone is none of the thing promised."""
    other = deed.words < thing and "do" not in (deed.verb, *verbs) and promises_deeds.kind(deed.verb) not in map(promises_deeds.kind, verbs)
    return other or told_near.only_whom(deed.words, job)


def _alike(deed: Deed, job: dict) -> bool:
    verb, words = open_jobs.verb_and_words(job["text"])
    named = promises_read.words_of(job.get("full") or job["text"])
    verbs = job.get("deeds") or {verb}
    first = promises_read.words_of(verb)
    if first and first <= deed.words:  # "Passport", "Dentist at 3": the job names its thing and no verb
        words, verbs = named, {""}
    thing = (named if job.get("full") else words).difference(*map(promises_read.words_of, verbs))
    if not thing or not (deed.words <= thing or thing <= deed.words) or _only_beside(deed, thing):
        return False
    #: Less said than the job names ("I called mum", of the party) is it by the same kind of deed; "I bought a car" is not
    #: "book the car service".
    if _says_too_little(deed, job, thing, verbs):
        return False
    #: Sending a parcel is not fetching one.
    if promises_deeds.kind(deed.verb) == "hand" and verbs & _FETCH:
        return False
    return _does(deed.verb, verbs)


_FETCH = frozenset({"collect", "pick up", "fetch"})
_BESIDE = re.compile(r"\b(?:about|for|with|from|to|near|by)\b", re.I)


def _only_beside(deed: Deed, thing) -> bool:  # noqa: ANN001
    """Whether the job's thing is only what the deed was about: "I called my sister about the vet" is no call to the vet."""
    done_to = promises_read.words_of(_BESIDE.split(deed.said, maxsplit=1)[0]) & deed.words
    return bool(done_to) and not done_to & thing


def _does(verb: str, verbs) -> bool:  # noqa: ANN001
    return any(not v or promises_deeds.settles(verb, v) or promises_deeds.kind(verb) == promises_deeds.kind(v) for v in verbs)


def listed_already(deed: Deed, job: dict) -> bool:
    """Whether a thing still to do is on the list: fewer words than the job's do ("book the ferry" of the tickets)."""
    return _alike(deed, job) and not (told_whose.someone_elses(deed.thing, job) or told_whose.narrower(deed.thing, job))


def left_out(session: Session, text: str, title) -> list[dict]:  # noqa: ANN001
    """The open jobs to buy a thing said in fewer words than they have ("milk" of "buy oat milk")."""
    from tessellate.ai import task_acts

    found = [j for d in deeds(text) for j in task_acts.open_items(session, title)
             if _alike(d, j) and told_whose.wider(d.thing, j) and not (told_whose.someone_elses(d.thing, j) or told_whose.narrower(d.thing, j))]
    return [j for i, j in enumerate(found) if j not in found[:i]]


def offered(session: Session, answer: str, title, done: bool = False) -> list[dict]:  # noqa: ANN001
    """The jobs `answer` names, in its order. An offer is about these and a yes reaches no other: the person's words are
    not read a second time for which jobs they meant."""
    from tessellate.ai import task_acts

    #: The app links a reminder's name before it sends the answer (`api/chat_named_links.py`).
    answer = _REMINDER_LINK.sub(r"\1", answer)
    plans = []
    for name in _QUOTED.findall(answer):
        #: A name cut short ends inside a word.
        whole = name.rsplit(" ", 1)[0] if name.endswith("…") else name
        if about := promises_read.words_of(whole):
            plans += open_jobs.of_plans(session, about, title, done)
    pool = open_jobs.joined([*task_acts.open_items(session, title, done), *plans]) + open_jobs.of_promises(session, done, side=promises.THEIRS)
    found: dict[int, dict] = {}
    for job in pool:
        if (at := answer.find(named(job))) >= 0:
            found.setdefault(at, job)
    return [found[at] for at in sorted(found)]


def same_doing(verb: str, job: dict) -> bool:
    """Whether a verb said of "it" is what the job asks for: "I haven't returned it" of "return the books"."""
    return _does(verb, job.get("deeds") or {open_jobs.verb_and_words(job["text"])[0]})


def matches(session: Session, text: str, title, done: bool = False) -> tuple[list[dict], bool]:  # noqa: ANN001
    """The open jobs these words settle (or with `done` those marked done already), and whether each of the things said is
    one job (then a yes means all of them)."""
    from tessellate.ai import task_acts

    if off := _OFF.match(plain_typing.spelled(text or "").strip().rstrip(".!")):
        read = [(made("do", told_near.without_kind(off["rest"]), text), [])]
    else:
        read = [_of_sentence(s) for s in _told(text)]
    if not any(whole or split for whole, split in read):
        return _theirs(session, text, done), True
    items = task_acts.open_items(session, title, done)

    def of(deed: Deed) -> tuple[list[dict], bool]:
        return _settled_by(deed, items, open_jobs.of_plans(session, deed.words, title, done, verb=deed.verb))

    each = [jobs for whole, split in read for jobs in _of_told(whole, split, of)]
    clear = all(len(jobs) <= 1 for jobs in each)
    return open_jobs.joined(_each_once(each, told_near.kind_said(off["rest"]) if off else "")) + _theirs(session, text, done), clear


def _each_once(each: list[list[dict]], kind: str) -> list[dict]:
    """The jobs of every sentence, each one once; of `kind` alone when it was said and there is one."""
    found: list[dict] = []
    for job in (job for jobs in each for job in jobs):
        found += [job] * (job not in found)
    return [i for i in found if kind and i["kind"] == kind] or found


def _settled_by(deed: Deed, items: list[dict], plans: list[dict]) -> tuple[list[dict], bool]:
    """The jobs one deed settles, and whether one of them is just what was said."""
    mine = open_jobs.joined([i for i in (*items, *plans) if settled(deed, i)])
    #: "Call the vet about Biscuit" over "call the vet" when that is what was said.
    close = [i for i in mine if open_jobs.verb_and_words(i["text"])[1] == deed.words]
    if len(close) == 1:
        return close, True
    #: Said in other words than the job's: "the portfolio thing" of "Portfolio review". It is asked about, never ticked.
    return mine or told_near.jobs(deed, items), False


def _of_told(whole: Deed | None, split: list[Deed], of) -> list[list[dict]]:  # noqa: ANN001
    """The jobs of one sentence, a list for each thing it says: read whole when that names a job, else in its parts."""
    mine, exact = of(whole) if whole else ([], False)
    return [mine] if exact or mine and len(split) < 2 else [of(deed)[0] for deed in split]


#: "Got the budget off Tom", "I have the photos from Lena".
_GOT_FROM = re.compile(r"^(?:(?:i|we)(?:['’]ve| have)? )?(?:just |finally |now )*(?:got|received|had|have) (?P<rest>.+?) (?:back )?(?:off|from|off of) (?P<who>[\w'’ -]+?)(?: \w+ly| today| yesterday| at \w+)?$", re.I)
_SENT_OVER = re.compile(r" (?:over|across|through|round|along)$", re.I)


def _theirs(session: Session, text: str, done: bool) -> list[dict]:
    """What somebody promised and the message says they have done: "Priya sent me the budget"."""
    found = []
    for job in open_jobs.of_promises(session, done, side=promises.THEIRS):
        who = job["who"].casefold()
        what = {**job, "full": ""}  # whose it is has been read off the sentence
        parts = dict.fromkeys(p for s in _told(text) for p in (s, *_NEXT.split(s)) if p)
        if any((deed := _their_deed(who, p)) and settled(deed, what) for p in parts):
            found.append(job)
    return found


def _their_deed(who: str, sentence: str) -> Deed | None:
    """What the sentence says `who` did: "got the budget off Tom", "Tom sent the budget over"."""
    got = _GOT_FROM.match(sentence)
    if got and got["who"].casefold() == who:
        return made("arrive", got["rest"], sentence)
    if not sentence.casefold().startswith(f"{who} "):
        return None
    deed = _MINE.match(f"i{_SENT_OVER.sub('', _without_ends(sentence[len(who):]))}")
    verb = plain_verb(deed["verb"]) if deed else ""
    return made(*promises_deeds.longest(f"{verb} {deed['rest'].strip()}"), sentence) if verb else None


def ends_a_job(text: str) -> bool:
    """Whether the message is only a thing done of the kind a to-do list holds ("I called my sister"); "fixed costs" and
    "paid invoices" are looked for."""
    said = [d for d in deeds(text) if d.verb != READY]
    #: "Did the export fix ship" and "did the washing" read alike: one no open job settles is taken as asked.
    if re.match(r"did\b", _LEAD.sub("", text.strip()), re.I):
        return False
    whole = re.match(r"^\S+ (?:the|my|our|a|an|that)\b", _LEAD.sub("", text.strip()), re.I) or not _BARE_ONLY.match(_LEAD.sub("", text.strip()))
    return len(said) == 1 and len(text.split()) <= 12 and bool(whole) and (said[0].verb == ARRIVE or promises_deeds.kind(said[0].verb) in _JOBS)


#: An arrival ends no job by itself, so nothing is said of the list.
ARRIVED = "Thanks for telling me. Save it as a note?"
NONE_OPEN = "Thanks for telling me. No open job in your notes is about that. Save it as a note?"


def already(jobs: list[dict]) -> str:
    """What is said to a job told as done that is marked done."""
    return f"{listed([named(j) for j in jobs[:MOST]])} {'is' if len(jobs) == 1 else 'are'} marked done already."


def named(job: dict) -> str:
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
        return f"{named(jobs[0])} is still open. Mark it done?", ["Mark it done", BOTH if more else SAVE]
    shown = jobs[:MOST]
    lines = "\n".join(f"{n}. {named(j)}" for n, j in enumerate(shown, 1))
    if clear and len(jobs) <= MOST:
        many = _OFFERS.get(len(jobs), "them all")
        return f"These are still open:\n\n{lines}\n\nMark {many} done?", [f"Mark {many} done", *(f"Only the {place(n)}" for n in range(1, len(shown) + 1))][:MOST]
    left = f"\n\nAnd {len(jobs) - MOST} more like it." if len(jobs) > MOST else ""
    return f"More than one open job fits that:\n\n{lines}{left}\n\nWhich one is done?", [f"The {place(n)}" for n in range(1, len(shown) + 1)]


def place(n: int) -> str:
    return ("first", "second", "third", "fourth")[n - 1]


_REMINDER_LINK = re.compile(r"\[([^\[\]]*)\]\(#/reminders/\d+\)")
_QUOTED = re.compile(r"“([^“”]+)”")
_ALL = re.compile(r"\b(?:both|all|them all|every ?one|each|everything)\b", re.I)
_BUT = re.compile(r"\b(?:not|except|without|apart from|(?:all|both|everything|every ?one) but)\b", re.I)


#: "No, not the checklist, I meant": what comes after it is what is picked.
_MEANT = re.compile(r"^(?:(?:no|nope|nah|sorry|oops|actually|wait)[\s,.]+)*(?:not .+?[\s,.;:-]+(?=(?:i meant?|but|just|only)\b))?(?:(?:i meant?|but|it['’]?s)\s+)*", re.I)


def picked(jobs: list[dict], only: str) -> list[dict]:
    """"The second", "just the vet one", "all but the first": the jobs those words pick of the ones that were listed."""
    low = _MEANT.sub("", re.sub(r"^(?:but )?(?P<x>(?:only|just) .+?),? (?:and )?not\b.*$", r"\g<x>", only.casefold())).strip(" .!")
    at = _of_kind(jobs, low) or _places(jobs, low) or _worded(jobs, promises_read.words_of(low))
    if _BUT.search(low):
        return [j for i, j in enumerate(jobs) if i not in at] if at else []
    return jobs if not at and _ALL.search(low) else [j for i, j in enumerate(jobs) if i in at]


def _of_kind(jobs: list[dict], low: str) -> set[int]:
    """The places of "the reminder" or "the checklist one", where the jobs are not all of that kind."""
    kind = told_near.kind_said(low)
    at = {i for i, j in enumerate(jobs) if kind and j["kind"] == kind}
    return at if len(at) < len(jobs) else set()


def _worded(jobs: list[dict], words) -> set[int]:  # noqa: ANN001
    return {i for i, j in enumerate(jobs) if words & promises_read.words_of(f"{j['text']} {j['where']}")}


def _places(jobs: list[dict], low: str) -> set[int]:
    """The places in the list that "the first", "the last" and "2" name."""
    at = {n - 1 if n > 0 else len(jobs) - 1 for w, n in PLACES_IN_LIST.items() if re.search(rf"\b{re.escape(w)}\b", low)}
    at |= {int(n) - 1 for n in re.findall(r"\b([1-9])\b", low)}
    return {i for i in at if 0 <= i < len(jobs)}


def plan(session: Session, parsed: dict, c: dict) -> dict:
    """The card for a yes to `offer`: every job it named, or the ones `only` picks, marked done; with `note`, the words kept too."""
    from tessellate.ai import task_acts

    jobs = offered(session, parsed["offered"], lambda note: c["note_title"](note.content or ""))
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
