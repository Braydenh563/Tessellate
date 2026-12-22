"""What a note carries beside its text (tags, a title, a category, links), as a question names it.

Its own file so `composer_lists` and `composer_empty` can both read it: the second reaching into the first closed an
import cycle (tests/test_complexity.py).
"""

from __future__ import annotations

import re

from tessellate.core.lazyre import lazy_compile

#: "notes without tags", "without a title": what a note carries beside its text.
#: These are not words a note mentions, so a note without them is a count
#: of the notebook (`notebook_stats`), never a "do not mention" list.
_METADATA_WORDS = frozenset(
    "tag tags title titles category categories folder folders space spaces link links label labels attachment attachments reminder reminders".split()
)


def is_metadata(words: str) -> bool:
    return all(w in _METADATA_WORDS for w in re.findall(r"[a-z]+", words.lower()) if w not in ("a", "an", "any", "no", "the"))


#: "notes without links", "notes have no category", "any untagged notes": the end names what a note carries.
_LACKS = lazy_compile(r"\bnotes?\b.*?\b(?:without|missing|with no|(?:have|has) no) (?P<what>[a-z ]{3,30})$|\b(?:untagged|untitled) notes?$", re.I)


def lacks_metadata(question: str) -> bool:
    """Whether a question is about notes that carry no tag, title, category or link: none of those is a word to say
    the notes leave out."""
    found = _LACKS.search(" ".join((question or "").split()).strip(" ?.!"))
    return bool(found) and (not found.group("what") or is_metadata(found.group("what")))
