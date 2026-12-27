"""The jobs a message lists, in the person's own words: the plan needs no model when the person wrote it.

A real 7B, asked to do three listed things, planned one of them and invented two more. So a list that reads cleanly is
the plan (`agent._step_stream`); anything less, a wrong count, a job with no doing word, a job that leans on another
("then pin it"), a cut inside quotes, answers nothing and the model plans as before.
"""

from __future__ import annotations

import re

from tessellate.ai import realise
from tessellate.core.lazyre import lazy_compile

_DO = (
    r"(?:tag|untag|pin|unpin|remind|make|create|add|append|move|file|link|unlink|delete|rename|set|edit|archive|save|"
    r"put|write|mark|note|find|list|open|summari[sz]e|star|favou?rite|schedule|tick|merge|restore)\b"
)
_COUNTS = {"two": 2, "three": 3, "four": 4, "five": 5, "six": 6}
_COUNTED = lazy_compile(
    r"^(?:please\s+)?do (?:these |the following )?(?P<n>two|three|four|five|six|[2-6]) (?:things|jobs|tasks)\s*:\s*", re.IGNORECASE
)
_FIRST = lazy_compile(r"^(?:please\s+)?first(?:ly)?,?\s+", re.IGNORECASE)
_IN_TURN = lazy_compile(r"[,;.]?\s+(?:and\s+)?(?:then|next|finally|lastly),?\s+", re.IGNORECASE)
_IN_A_LIST = lazy_compile(rf"(?:\s*[,;]\s*(?:and\s+)?(?:then\s+)?|\s+and\s+(?:then\s+)?)(?={_DO})", re.IGNORECASE)
_A_JOB = lazy_compile(rf"^{_DO}\s+\S", re.IGNORECASE)
_LEANS = lazy_compile(r"\b(?:it|its|them|those|that one|both)\b", re.IGNORECASE)


def _clean(job: str) -> bool:
    return bool(_A_JOB.match(job)) and job.count('"') % 2 == 0 and job.count("“") == job.count("”")


def read(question: str) -> list[str]:
    """Two to six jobs in the order given, or [] when the message does not plainly list them."""
    text = " ".join((question or "").split()).rstrip(" .!")
    counted = _COUNTED.match(text)
    first = None if counted else _FIRST.match(text)
    if not (counted or first) or text.endswith("?"):
        return []
    parts = (_IN_A_LIST if counted else _IN_TURN).split(text[(counted or first).end():])
    wanted = (_COUNTS.get(counted["n"].lower()) or int(counted["n"])) if counted else len(parts)
    if len(parts) != wanted or not 2 <= wanted <= 6 or not all(map(_clean, parts)) or any(map(_LEANS.search, parts[1:])):
        return []
    return [realise.opening(part) for part in parts]
