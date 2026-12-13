"""Find by meaning in a tool's own scan, with no index and no model (L-chat-464).

The notes search ORs a word with its related words inside the index
(`search/related_match`). The boards, documents and files tools scan their
rows' text in Python instead, so "the board with the arrows for the launch"
found nothing while no board says "arrows", and "taxes" never found
`tax-return-2025.xlsx`. Once the words as typed match nothing, these tests
read each word with its forms and its related words (`related_terms`):
every word first, then any of them.
"""

from __future__ import annotations

from collections.abc import Callable

from tessellate.ai import meaning, related_terms

#: A request's own words, never the thing asked for.
_FILLER = meaning.FILLER | frozenset({"about", "regarding", "called", "named", "titled", "at", "by"})


def things(query: str, related: bool = True) -> list[list[str]]:
    """Each word `query` names, as itself, its forms and (`related`) its related words."""
    words = [w for w in meaning.words_of(query) if w not in _FILLER and len(w) > 2 and not w.isdigit()]
    return [list(dict.fromkeys([*related_terms.forms(w), *(related_terms.related(w) if related else ())])) for w in dict.fromkeys(words)]


def _every(held: list[list[str]]) -> Callable[[str], bool]:
    return lambda text: meaning.holds(held, text)


def tests(query: str) -> list[Callable[[str], bool]]:
    """The tests a scan tries in turn once the words as typed found nothing:
    every word in one of its forms ("taxes" is `tax-return`), then every word
    or a word related to it, then any by a related word; none when nothing
    would be added."""
    own, held = things(query, related=False), things(query)
    out = [_every(own)] if any(len(group) > 1 for group in own) else []
    if held != own:
        out.append(_every(held))
        #: Then any word read through its related words alone: "budget nothing"
        #: still finds nothing, its typed word already asked for every word.
        kin = [kept for group, typed in zip(held, own) if (kept := [w for w in group if w not in typed])]
        if len(held) > 1 and kin:
            out.append(lambda text: meaning.missing(kin, text) < len(kin))
    return out
