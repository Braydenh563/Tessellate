"""A period's notes said by theme (L-chat-337, composer audit 1206 #21).

"Summarise this month" was a dated log, a line a day; a month is read by what
it was about: the notes that share a word in their titles or first lines are
one theme ("Garden: Garden plan, Garden pests"), named by that word, largest
first, and the notes no theme holds come last. Pure text over the notes made
in the window; `activity.answer` decides when a window is long enough.
"""

from __future__ import annotations

import re
from collections import Counter

from sqlalchemy import select
from sqlalchemy.orm import Session

#: A window of more than a week is read by theme; a week or less stays a log by day.
MIN_DAYS = 8
#: Fewer made notes than this are a short log already.
MIN_NOTES = 4
#: Themes said, and notes named on the "Also" line, before the rest are counted.
_THEMES = 5
_ALSO = 6
_HEAD = 60
_NOTE_ID = re.compile(r"\(#/notes/(\d+)\)")
_COUNT = ("no", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten")


def _n(count: int) -> str:
    return _COUNT[count] if count < len(_COUNT) else str(count)


def _stems(text: str) -> dict[str, str]:
    """Each stem of a text's words with the first way the text writes it; never a number."""
    from tessellate.ai.composer_ask import _words

    out: dict[str, str] = {}
    for word in re.findall(r"[A-Za-z][A-Za-z'-]{2,}", text):
        got = _words(word)
        if got and got[0] not in out:
            out[got[0]] = word
    return out


def _read(content: str) -> tuple[dict[str, str], dict[str, str]]:
    """A note's title stems and the stems of its title and first words."""
    from tessellate.ai import composer_read

    content = str(content or "")
    _name, start = composer_read._title(content)  # noqa: SLF001
    title = content[:start] if start else ""
    head = " ".join(content[start or 0:].split()[:_HEAD])
    return _stems(title), {**_stems(head), **_stems(title)}


def _best(notes: list[tuple[str, dict[str, str], dict[str, str]]], left: list[int]) -> tuple[str, list[int]] | None:
    """The stem most of the `left` notes share (a title stem counts twice, and one title must hold it), with its notes."""
    score: Counter[str] = Counter()
    holders: dict[str, list[int]] = {}
    for i in left:
        for stem in notes[i][2]:
            score[stem] += 2 if stem in notes[i][1] else 1
            holders.setdefault(stem, []).append(i)
    ranked = [s for s in score if len(holders[s]) > 1 and any(s in notes[i][1] for i in holders[s])]
    if not ranked:
        return None
    stem = min(ranked, key=lambda s: (-score[s], -len(holders[s]), s))
    return stem, holders[stem]


def _group(notes: list[tuple[str, dict[str, str], dict[str, str]]]) -> tuple[list[tuple[str, list[str]]], list[str]]:
    """Greedy themes: the best shared stem, its notes taken out, then the next; what no two notes share is left loose."""
    left = list(range(len(notes)))
    found: list[tuple[str, list[str]]] = []
    while len(found) < _THEMES and (best := _best(notes, left)):
        stem, held = best
        word = next(notes[i][1][stem] for i in held if stem in notes[i][1])
        found.append((word[:1].upper() + word[1:].lower(), [notes[i][0] for i in held]))
        left = [i for i in left if i not in held]
    return found, [notes[i][0] for i in left]


def _names(links: list[str], cap: int) -> str:
    shown = links[:cap]
    more = len(links) - len(shown)
    if more:
        return ", ".join(shown) + f" and {_n(more)} more"
    return ", ".join(shown[:-1]) + " and " + shown[-1] if len(shown) > 1 else shown[0]


def lines(session: Session, rows: list[tuple]) -> list[str] | None:
    """The made notes of `rows` as theme lines, or None when they are too few or no two share a theme."""
    from tessellate.core.database import Entry

    made = [(r[3], int(m.group(1))) for r in rows if r[1] == "made" and r[2] == "note" and (m := _NOTE_ID.search(r[3]))]
    if len(made) < MIN_NOTES:
        return None
    contents = dict(session.execute(select(Entry.id, Entry.content).where(Entry.id.in_({i for _l, i in made}))).all())
    found, loose = _group([(link, *_read(contents.get(ident) or "")) for link, ident in made])
    if not found:
        return None
    said = [f"- **{word}** ({_n(len(links))} notes): {_names(links, _ALSO)}." for word, links in found]
    if loose:
        said.append(f"- **Also:** {_names(loose, _ALSO)}.")
    return said
