"""A word that only names what a tag's word names, read as that tag word (L-general-187).

"Kyoto trip" is #japan's and "Jogging" #running's, with no model: `related_terms` says which words
are related. The rules keep it from reading everyday words as tags (measured on the tag eval,
`tests/test_tag_suggestions.py`: "cycle" is not #running, "seminar" is not #lecture).
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Callable

from tessellate.ai import related_terms
from tessellate.ai.lexical_filing import tokens

#: A word names a tag's word only through the first few words it is related to (nearest first).
NEAREST_RELATED = 2
#: A tag on more notes than this is a kind of note, not a subject a related word can name.
RELATED_TAG_NOTES_MAX = 4

_WORD = re.compile(r"[A-Za-z]{4,}")


def tag_words(tag: str) -> list[str]:
    return tokens(tag.replace("/", " ").replace("-", " "))


def _says(word: str, known: set[str]) -> bool:
    return word in known or any(form in known for form in related_terms.forms(word))


def _subject_tags(docs: list) -> set[str]:
    """The words of the tags of one word that few notes carry: a place or an activity, not a kind of note
    ("lecture"), and not a word of a longer tag ("tools" is not #app idea's "app")."""
    on_notes = Counter(
        word for _id, doc in docs for word in {w for tag in doc.tags if len(tag_words(tag)) == 1 for w in tag_words(tag)}
    )
    return {word for word, count in on_notes.items() if count <= RELATED_TAG_NOTES_MAX}


def reader(docs: list, known: set[str], content: str) -> Callable[[str], str | None]:
    """`word -> the tag word it names`, or None. A note that already says one of the tags' words is read as
    written ("Krebs cycle" saying a tag's word needs no "cycle" read as #running); a word the notebook already
    writes ("bill", "seminar") means what its notes use it for."""
    if any(_says(found.group(0).lower(), known) for found in _WORD.finditer(content)):
        return lambda _word: None
    #: A tag word in its bases too ("running" is held as "run"), so the lists' words meet it.
    by_form = {form: word for word in sorted(_subject_tags(docs)) for form in related_terms.forms(word)}
    used = {word for _id, doc in docs for word in doc.words}

    def related(word: str) -> str | None:
        if _says(word, known) or any(form in used for form in related_terms.forms(word)):
            return None
        near = related_terms.close(word)[:NEAREST_RELATED]
        return next((by_form[f] for w in near for f in related_terms.forms(w) if f in by_form), None)

    return related
