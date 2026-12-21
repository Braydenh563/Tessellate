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
