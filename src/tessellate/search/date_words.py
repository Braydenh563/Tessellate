"""A day or a month typed into the search box is a word as well as a date.

"Thursday demo notes" is a note's title and "3 january" is what a note says,
and both came back empty: the date was taken out of the query and kept only as
"written then" (audit 2026-12-22). The notes that say the words come first
now, and the ones written then follow. A stretch ("last week", "since March",
"two weeks ago") and a question about the writing ("what did I write in
March") are only ever about when, so they stay the window alone.
"""

from __future__ import annotations

import re
from collections.abc import Callable

from tessellate.core.lazyre import lazy_compile
from tessellate.search import query as query_understanding

_DAY_OR_MONTH = lazy_compile(
    r"\b(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sept?(?:ember)?|oct(?:ober)?"
    r"|nov(?:ember)?|dec(?:ember)?|(?:mon|tues|wednes|thurs|fri|satur|sun)days?)\b",
    re.I,
)
#: A stretch or a distance from today: said of the writing, never of what a note says.
_STRETCH = lazy_compile(r"\b(?:last|this|next|past|previous|ago|since|before|after|until|till|between|from|to|through|recent(?:ly)?)\b", re.I)
_WRITING = lazy_compile(r"\b(?:wrote|written|write|saved?|added|made|created|captured|noted?|did|have)\b", re.I)


def names_a_date(q: str, asked) -> bool:  # noqa: ANN001
    """Whether the window came from a day or month a note could just as well say."""
    phrase = asked.when_phrase
    if not phrase or not _DAY_OR_MONTH.search(phrase) or _STRETCH.search(phrase):
        return False
    return not _WRITING.search(q)


def _says(row: dict, words: list[str]) -> bool:
    text = " ".join(str(row.get(column) or "") for column in ("title", "body", "tags"))
    return all(re.search(rf"\b{re.escape(word)}", text, re.I) for word in words)


def with_the_words(q: str, asked, read: Callable[..., tuple]) -> tuple:  # noqa: ANN001
    """The rows that say the date's words, then the rows written then."""
    words = [word for word in re.findall(r"\w+", asked.when_phrase) if word.lower() not in query_understanding.STOPWORDS]
    said, terms, _ = read(query_understanding.understand(q, dates=False))
    said = [scored for scored in said if _says(scored.row, words)]
    seen = {(scored.row["kind"], scored.row["ref_id"]) for scored in said}
    then, then_terms, by_limit = read(asked)
    rest = [scored for scored in then if (scored.row["kind"], scored.row["ref_id"]) not in seen]
    return [*said, *rest], [*terms, *(term for term in then_terms if term not in terms)], by_limit
