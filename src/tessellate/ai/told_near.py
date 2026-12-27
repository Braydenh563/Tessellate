"""The open job a deed is about when it is told in other words than the job's (L-chat-7963): "done the portfolio thing for
the designer job" of "Portfolio review for the designer role".

Read after `told_done.settled`, which goes by the job's own words, finds nothing. What is found here is asked about like
any other ("Mark it done?") and nothing is ticked before the yes, so it may be wrong now and then, and must seldom be."""

from __future__ import annotations

import re

from tessellate.ai import open_jobs, promises_deeds, promises_read, told_whose

#: Words that say no more than "it".
_EMPTY = frozenset("thing stuff bit bits people guy guys folk job role one ones lot whole other rest reminder task item checklist new old".split())
_SAME = {"pic": "photo", "pictur": "photo", "snap": "photo", "mom": "mum", "mail": "email", "tix": "ticket", "appt": "appoint", "fone": "phone", "docs": "document"}
#: How much of two words must be one to be one word: "registered" and "registration", "plants" and "houseplants".
_ALIKE = 5
_KIND = re.compile(r"\b(?P<kind>reminder|checklist|check-?list item|list item|task|promise)s?$", re.I)


def without_kind(name: str) -> str:
    return _KIND.sub("", name.strip()).strip() or name


def kind_said(name: str) -> str:
    """The kind of row a name ends on: "the launch email reminder" is a reminder's. "" when it says none."""
    found = _KIND.search(re.sub(r" ones?$", "", name.strip(), flags=re.I))
    said = found["kind"].casefold() if found else ""
    return said if said in ("reminder", "promise", "") else "checklist"


def _plain(words) -> set[str]:  # noqa: ANN001
    return {_SAME.get(w, w) for w in words if w not in _EMPTY}


def _one(a: str, b: str) -> bool:
    if a == b:
        return True
    short, long = sorted((a, b), key=len)
    return len(short) >= _ALIKE and (long.startswith(short) or long.endswith(short)) or len(short) > _ALIKE and a[:_ALIKE + 1] == b[:_ALIKE + 1]


def shared(words, job: dict) -> tuple[int, int]:  # noqa: ANN001
    """How many of `words` the job has, and how many it has not."""
    named = _plain(promises_read.words_of(f"{job.get('full') or ''} {job['text']}"))
    mine = _plain(words)
    has = sum(any(_one(w, n) for n in named) for w in mine)
    return has, len(mine) - has


def about(words, items: list[dict]) -> list[dict]:  # noqa: ANN001
    """The jobs that have all these words, or all but one of three or more: what a name alone picks, whatever is done to it."""
    scored = [(has - missing, i) for i in items for has, missing in (shared(words, i),) if has and (not missing or missing == 1 and has > 1)]
    best = max((score for score, _ in scored), default=0)
    found = [i for score, i in scored if score == best]
    #: "Long run, 14 km" over "same breakfast as the long runs": a job's name opens on what it is.
    return open_jobs.joined([i for i in found if shared(words, {"text": i["text"].split()[0]})[0]] or found)


def jobs(deed, items: list[dict]) -> list[dict]:  # noqa: ANN001
    """The jobs of `items` that `deed` (`told_done.Deed`) is nearest to: one row a job, the best alone."""
    scored = [(score, i) for i in items if (score := _score(deed, i))]
    best = max((score for score, _ in scored), default=0)
    return open_jobs.joined([i for score, i in scored if score == best])


def only_whom(words, job: dict) -> bool:  # noqa: ANN001
    """"I messaged Priya" names who a promise is to and nothing of the budget they were promised."""
    who = promises_read.words_of(job.get("who") or "")
    verb = open_jobs.verb_and_words(job["text"])[0]
    return bool(words) and words <= who and bool(promises_read.words_of(job["text"]) - who - promises_read.words_of(verb))


def _other(deed, job: dict, has: int) -> bool:  # noqa: ANN001
    """Somebody else's thing, or one shared word that is another thing."""
    return only_whom(deed.words, job) or told_whose.someone_elses(deed.thing, job) or has == 1 and (told_whose.narrower(deed.thing, job) or told_whose.wider(deed.thing, job))


def _score(deed, job: dict) -> int:  # noqa: ANN001
    has, missing = shared(deed.words, job)
    if _other(deed, job, has):
        return 0
    verbs = job.get("deeds") or {open_jobs.verb_and_words(job["text"])[0]}
    same = any(promises_deeds.kind(deed.verb) == promises_deeds.kind(v) for v in verbs if v) or shared({deed.verb}, job)[0] > 0
    #: One word shared is enough only when it is the whole of what was said, of the same doing.
    if not (has > 1 and missing < 2 or has == 1 and not missing and same):
        return 0
    #: A deed of another kind than the job's is another deed: "paid the launch designer" is not "email the launch designer".
    fits = same or promises_deeds.kind(deed.verb) == "done" or any(promises_deeds.settles(deed.verb, v) for v in filter(promises_deeds.is_known, verbs))
    return 2 * has - missing if fits else 0
