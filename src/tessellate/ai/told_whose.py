"""Whose thing it is, and which one: the two things a job must share with what was said of it (L-chat-7963).

"Beth's dentist appointment is off" is no word on my appointment, and "I bought almond milk" does not buy the milk on my
list. Names are compared by their own words with only the plural taken off, so "a painting" is not "paint"."""

from __future__ import annotations

import re

from tessellate.ai import open_jobs, promises_deeds

#: "Beth's", "the kids'", "Tom's": the word before what is theirs. "Today's" and "this week's" name a day.
_OWNED = re.compile(r"\b(?P<who>[\w-]+?)(?:['’]s|(?<=s)['’])(?= +(?!(?:off|on|been|got|not|cancell?ed|called)\b)[\w-])", re.I)
#: "Dad's prescription": whose, and the word for what.
_OWNERS_THING = re.compile(r"\b([\w-]+)['’]s +([a-z]+)", re.I)
_NO_OWNER = frozenset("it that this there here what who let he she one today tonight tomorrow yesterday week month year morning afternoon evening weekend "
                      "monday tuesday wednesday thursday friday saturday sunday".split())
#: "His", "their" and "her dentist" are somebody else whatever the list says.
_PRONOUN = re.compile(r"\b(?:his|their|her(?= +(?!(?:the|a|an|my|our|some|that|this|back|up|and|about|for|at|on|in|to|yet|too|today|yesterday|tonight|tomorrow)\b)[a-z]))\b", re.I)
#: "For Dad", "for Nina": done for somebody the list does not name.
_FOR = re.compile(r"\b[Ff]or (?:my )?(?P<who>[Mm]um|[Mm]om|[Dd]ad|[Nn]an|[Gg]ran(?:ny|dma|dpa|dad)?|(?!(?:I|Mon|Tue|Wed|Thu|Fri|Sat|Sun|Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec|Christmas|Easter)\b|\w+day\b)[A-Z][a-z]+)\b")
#: Where the thing ends and a time, a place or what it was about begins.
_DETAIL = re.compile(r"(?<=\w)(?:\s*[,;:(.!]| [-–] |\s+(?:at|on|for|with|from|before|after|about|in|into|every|until|by|to|this|next|because|cos|so|and|but|when|while|yesterday|today|tonight|tomorrow)\b).*$", re.I)
#: Words that change how much or how it was said, not which thing: an article, "another", a measure.
_PLAIN = frozenset(
    "a an the my our your that this those these some any all both another more new few quick bit of lot couple pack packet pint bag box bottle loaf carton dozen "
    "tin jar roll litre thing stuff one them it him her own back up out off over round in just already now again too as well finally also actually last next first "
    "today tonight tomorrow yesterday morning afternoon evening night week weekend month monday tuesday wednesday thursday friday saturday sunday me us "
    #: What `told_near` reads as saying no more than "it".
    "bit bits people guy guys folk job role ones whole other rest reminder task item checklist old".split()
)
#: "The dentist appointment" is the dentist.
_OCCASION = frozenset("appointment appt session class lesson meeting visit check-up checkup booking trip practice event".split())
_PARTS = re.compile(r"[:;,(]| [-–] ")
_WORD = re.compile(r"[a-z][a-z'’-]*", re.I)


_SAME = {"pic": "photo", "picture": "photo", "snap": "photo", "mom": "mum", "mail": "email", "tix": "ticket", "appt": "appointment", "fone": "phone", "docs": "document"}


def _one(word: str) -> str:
    word = _plural(re.sub(r"['’]s?$", "", word.casefold()))
    return _SAME.get(word, word)


def _plural(word: str) -> str:
    if len(word) > 4 and word.endswith("ies"):
        return word[:-3] + "y"
    return word[:-1] if len(word) > 3 and word.endswith("s") and not word.endswith(("ss", "us", "is")) else word


def words(text: str) -> frozenset[str]:
    return frozenset(_one(w) for w in _WORD.findall(text) if w.casefold() not in _PLAIN)


def core(name: str) -> frozenset[str]:
    """The words that say which thing `name` is, without where, when and why."""
    return words(_DETAIL.sub("", name.strip()))


def of_job(text: str) -> frozenset[str]:
    """The words a job's thing goes by: "call the vet about Biscuit" is "vet"."""
    verb, _ = open_jobs.verb_and_words(text)
    name = promises_deeds.longest(text.strip().casefold())[1] if verb else text
    return core(name)


def _unsaid(said: frozenset[str], there: frozenset[str]) -> set[str]:
    """The words of `said` that `there` has in no form: "plants" is in "houseplants" and "registered" is "registration",
    and "painting" is not "paint"."""
    def has(word: str) -> bool:
        return any(word == other or min(len(word), len(other)) >= 5 and (word.endswith(other) or other.endswith(word))
                   or min(len(word), len(other)) >= 6 and word[:6] == other[:6] for other in there)

    return {w for w in said if not has(w)}


def all_of(job: dict) -> frozenset[str]:
    return words(f"{job.get('full') or ''} {job['text']} {job.get('who') or ''}")


def someone_elses(said: str, job: dict) -> bool:
    """Whether `said` speaks of the thing of somebody the job does not name."""
    #: "Gave Lena her pics": the person is named, and the job has them or nobody else's thing is meant.
    if (found := _PRONOUN.search(said)) and not words(said[: found.start()]) & all_of(job):
        return True
    if any(re.search(rf"\bmy {thing}", said, re.I) and _one(owner) not in words(said) for owner, thing in _OWNERS_THING.findall(job["text"])):
        return True  # "my prescription" is not "Dad's prescription"
    owners = {_one(o) for o in _OWNED.findall(said)} - _NO_OWNER
    return bool((owners | {_one(o) for o in _FOR.findall(said)}) - all_of(job))


def narrower(name: str, job: dict, *, occasion: bool = False) -> bool:
    """Whether `name` says more of the thing than the job has anywhere: "almond milk" of "buy milk"."""
    extra = _unsaid(core(name), all_of(job))
    if occasion:  # "the dentist appointment", "the houseplants watering"
        doing = job["text"].split(" ", 1)[0].casefold()
        extra = {w for w in extra - _OCCASION if not (w.endswith("ing") and w[:-3] == doing)}
    return bool(extra)


def wider(name: str, job: dict) -> bool:
    """Whether the job is to buy, and its thing has a word `name` leaves out: "milk" of "buy oat milk" is another thing to
    buy, where "the door" of "paint the front door" is the one door. A job that says more after its name ("call mum about
    the party") is not for that wider."""
    verb, _ = open_jobs.verb_and_words(job["text"])
    if job.get("full") or not core(name) or verb and promises_deeds.kind(verb) != "buy":
        return False
    #: "Mentioned the pressure" is the whole of what "Boiler service: mention the pressure" goes on to ask.
    rest = words(" ".join(_PARTS.split(job["text"])[1:]))
    if core(name) <= rest:
        return False
    return bool(_unsaid(of_job(job["text"]), words(name)))


def whole_of(said: str, name: str) -> str:
    """The thing with what follows it in the sentence, where "for Dad" is said."""
    at = said.find(name)
    return said[at:] if name and at >= 0 else name


def same_thing(name: str, job: dict) -> bool:
    return not (someone_elses(name, job) or narrower(name, job) or wider(name, job))
