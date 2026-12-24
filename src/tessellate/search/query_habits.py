"""Search-box habits and the Notes filter's `is:` words, read apart from `query.py` (L-general-2064, 2065).

Uppercase `NOT word` is `-word`, and uppercase `OR` or a bare `|` between words asks for any of them. Lowercase stays
ordinary words ("not" and "or" are words people write), so only the shouted form is an operator.

`IS_DERIVED` are the `is:` words the Notes filter box also takes (`NOTE_FLAGS` in notes-list.js; tests/test_search_is_words_2065.py
keeps the two in step). They are answered from the notes and their links, not from an index flag (`derived_is.py`);
`private` is known so it can say private notes are not searched, instead of "No filter called".
"""

from __future__ import annotations

from tessellate.core.lazyre import lazy_compile

IS_DERIVED = ("linked", "untagged", "untitled", "review", "private")
_NOT_WORD = lazy_compile(r"(?<!\S)NOT\s+(?=[\w])")
_OR_WORD = lazy_compile(r"(?<!\S)(?:OR|\|)(?!\S)")


def read_shouted(text: str) -> tuple[str, bool]:
    """The text with `NOT word` as `-word` and `OR` or `|` removed, and whether any word will do."""
    return _OR_WORD.sub(" ", _NOT_WORD.sub("-", text)), bool(_OR_WORD.search(text))


def private_notice(filters: dict[str, list[str]]) -> list[str]:
    if "private" not in (value.lower() for value in filters.get("is", [])):
        return []
    return ["Private notes are not searched here, by design. Open the Notes tab and type is:private in its filter."]


#: Words a digit after them counts with, rather than names: "top 3", "the last 5".
_COUNTING = frozenset("top last first next past previous latest newest recent oldest best only just over under around nearly almost least most".split())


def names_a_number(words: list[str], at: int, plain: frozenset[str], wide: bool = True) -> bool:
    """Whether the lone digit at `at` is part of what is looked for: it numbers the word before it ("week 2", "note 7")
    or belongs to a longer number ("1:5:5"). "3 books" and "top 3" say how many, which no note need repeat, and "x = 1"
    is code. `plain`: the stop words, which name nothing to number. Not `wide`: only a note's own number ("note 7")."""
    if not words[at].isdigit():
        return False
    before = words[at - 1] if at else ""
    if not wide:
        return before in ("note", "notes")
    after = words[at + 1] if at + 1 < len(words) else ""
    return before.isdigit() or after.isdigit() or (len(before) > 1 and before not in plain and before not in _COUNTING)


def without_lone_digits(terms: list[str]) -> list[str]:
    """`terms` less their one-digit numbers: what is searched when no note holds the number as well."""
    return [term for term in terms if len(term) > 1 or not term.isdigit()]
