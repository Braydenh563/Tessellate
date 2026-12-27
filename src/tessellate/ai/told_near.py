"""The open job a deed is about when it is told in other words than the job's (L-chat-7963): "done the portfolio thing for
the designer job" of "Portfolio review for the designer role".

Read after `told_done.settled`, which goes by the job's own words, finds nothing. What is found here is asked about like
any other ("Mark it done?") and nothing is ticked before the yes, so it may be wrong now and then, and must seldom be."""

from __future__ import annotations

import re

from tessellate.ai import open_jobs, promises_deeds, promises_read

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
    found = _KIND.search(name.strip())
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


def jobs(deed, items: list[dict]) -> list[dict]:  # noqa: ANN001
    """The jobs of `items` that `deed` (`told_done.Deed`) is nearest to: one row a job, the best alone."""
    scored = [(score, i) for i in items if (score := _score(deed, i))]
    best = max((score for score, _ in scored), default=0)
    return open_jobs.joined([i for score, i in scored if score == best])


def _score(deed, job: dict) -> int:  # noqa: ANN001
    has, missing = shared(deed.words, job)
    verb, _ = open_jobs.verb_and_words(job["text"])
    verbs = job.get("deeds") or {verb}
    known = {v for v in verbs if promises_deeds.is_known(v)}
    same = any(promises_deeds.kind(deed.verb) == promises_deeds.kind(v) for v in verbs if v) or shared({deed.verb}, job)[0] > 0
    #: A deed of another kind than the job's is another deed: "paid the launch designer" is not "email the launch designer".
    fits = same or promises_deeds.kind(deed.verb) == "done" or any(promises_deeds.settles(deed.verb, v) for v in known)
    if not fits or missing > 1 or not has or has < 2 and (missing or not same):
        return 0
    return 2 * has - missing
