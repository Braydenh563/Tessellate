"""What the notes' own list of figures settles: the dearest of what one note prices, the price of the one picked, the
nights between two days.

"Which tiles are the most expensive" compared a note's budget with another note's first price, though one note prices
each tile; "how much will the tiles cost if I pick zellige" was told the amounts could not be read; and "how many
nights in Japan" was given the four nights of one stop beside "3 to 17 April" (audit 1222). Each is read off the one
note that lists what is asked about. None when no note does, or two do equally: the turn goes on to the readers.
"""

from __future__ import annotations

import re
from datetime import date, datetime

from sqlalchemy.orm import Session

from tessellate.ai import ask_claim, ask_compare, ask_focus, realise, recognise, study
from tessellate.core.request_words import ASK_LEAD

_END = r"[?.!\s]*$"
_TOP = r"most expensive|priciest|dearest|most|highest"
_LOW = r"cheapest|least expensive|least|lowest"
#: "Which tiles are the cheapest", "which subscription costs most".
_WHICH = re.compile(rf"{ASK_LEAD}(?:which|what)\s+(?:one )?(?:of (?:my|the|our) )?(?P<what>[^,?]+?)\s+(?:is|are|was|were|costs?)\s+(?:me\s+)?(?:the\s+)?(?:(?P<low>{_LOW})|(?P<top>{_TOP})){_END}", re.I)
#: "What's my cheapest subscription", "what is the most expensive tile", "cheapest subscription".
_NAMED = re.compile(rf"{ASK_LEAD}(?:(?:what|which)(?:'s|’s|\s+is|\s+are|\s+was|\s+were)\s+)?(?:(?:my|the|our)\s+)?(?:(?P<low>cheapest|least expensive)|(?P<top>most expensive|priciest|dearest))\s+(?P<what>[^,?]+?){_END}", re.I)
#: "How many subscriptions do I have": the lines of the note that lists them.
_MANY = re.compile(rf"{ASK_LEAD}how many (?P<what>[a-z][a-z -]{{2,30}}?) (?:do i (?:have|pay for)|have i got|am i paying for|are there){_END}", re.I)
#: "List my subscriptions", "what subscriptions do I have": the whole of that note's list.
_ALL = re.compile(
    rf"{ASK_LEAD}(?:(?:list|show(?: me)?|give me|what(?:'s|’s| are| is))\s+(?:all )?(?:of )?my (?P<what>[a-z][a-z -]{{2,30}}?)"
    rf"|(?:what|which) (?P<held>[a-z][a-z -]{{2,30}}?) (?:do i (?:have|pay for)|have i got|am i paying for)){_END}", re.I)
_PICK = re.compile(
    rf"{ASK_LEAD}(?:how much|what)\s+(?:will|would|does|do|is|are)\s+(?:the |my |our )?(?P<what>[^,?]+?) (?:(?:cost(?: me| us)?|be) )?"
    rf"(?:if|when) (?:i|we)\s+(?:pick|choose|go (?:with|for)|use|buy|get|take)\s+(?:the |a |an )?(?P<one>[^,?]+?){_END}", re.I)
_NIGHTS = re.compile(
    rf"{ASK_LEAD}how many\s+(?P<unit>nights?|days?)\s+(?:(?:is|are|am|do|will)\s+(?:i|we|my|the|our)?\s*(?:going to )?(?:be |have |spend(?:ing)? |stay(?:ing)? )?)?"
    rf"(?:(?:in|at|away in|on)\s+)?(?:the |my |our )?(?P<what>[^,?]+?){_END}", re.I)
_PIECE = re.compile(r"[,;]\s+|\s+and\s+|\n+")
_COUNT = r"\b(\d+|an?|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|fourteen)[ -]"
_TOLD_NIGHTS = re.compile(_COUNT + r"nights?\b", re.I)
_TOLD_DAYS = re.compile(_COUNT + r"days?\b", re.I)

Said = tuple[str, int, str]
#: (the thing's name, its figure, the line that prices it).
Item = tuple[str, ask_compare.Figure, str]


def _items(sentence: str, now: datetime) -> list[Item]:
    """"Zellige in sage $92, metro $28": each thing a line prices, by the words before its one figure. A table's row is
    the table reader's."""
    if "|" in sentence:
        return []
    out = []
    for piece in _PIECE.split(re.sub(r"^\s*(?:[-*+]|\d+\.)\s+", "", sentence)):
        figures = ask_compare._amounts(piece, now)  # noqa: SLF001
        name = piece[: figures[0].at].rpartition(": ")[2].strip(" :=-–(") if len(figures) == 1 else ""
        if re.search(r"[A-Za-z]{2}", name):
            out.append((name, figures[0], sentence))
    return out


def _is_price(item: Item) -> bool:
    _, figure, sentence = item
    return bool(figure.sign or figure.per or (not figure.unit and ask_compare._COSTS.search(sentence)))  # noqa: SLF001


def _blocks(sentences: list[str]) -> list[list[str]]:
    """A note's lists, apart: "Paid so far:" opens another, so a deposit is never the cheapest of the quotes above it."""
    out: list[list[str]] = [[]]
    for sentence in sentences:
        if sentence.rstrip().endswith(":"):
            out.append([])
        out[-1].append(sentence)
    return out


def _lists(session: Session, about: list[str], now: datetime, words: ask_claim.Words) -> list[tuple[list[Item], int, str]]:
    """The notes about the thing that price more than one of it, the longest list first."""
    out = []
    for note_id, content, title, sentences in ask_claim.notes(session, words):
        named = set(title) | {w for s in sentences[:1] for w in words(s.partition(":")[0])}
        for block in _blocks(sentences):
            items = [i for s in block if ask_compare._holds(about, named | set(words(s.partition(":")[0]))) for i in _items(s, now) if _is_price(i)]  # noqa: SLF001
            if len(items) > 1 and all(ask_compare._like(items[0][1], i[1]) for i in items):  # noqa: SLF001
                out.append((items, note_id, content))
    return sorted(out, key=lambda row: -len(row[0]))


def _shown(item: Item) -> str:
    name, figure, _ = item
    return f"{realise.opening(name)}, {figure.shown}"


def _cite(item: Item, note_id: int, content: str) -> str:
    return f"{ask_focus.quoted(item[2])}, {ask_focus._cited(note_id, content)}"  # noqa: SLF001


def _most(m: re.Match, session: Session, now: datetime, words: ask_claim.Words) -> Said | None:
    about = words(m["what"])
    lists = _lists(session, about, now, words)
    if not lists or (len(lists) > 1 and len(lists[1][0]) == len(lists[0][0])):
        return None
    items, note_id, content = lists[0]
    best = (min if m["low"] else max)(i[1].value for i in items)
    first, *tied = [i for i in items if i[1].value == best]
    named = f"{_shown(first)}" if not tied else f"{realise.opening(first[0])} and {tied[0][0]}, {first[1].shown} each"
    return f"{named}: {_cite(first, note_id, content)}.", note_id, " ".join(about)


def _titled(session: Session, about: list[str], now: datetime, words: ask_claim.Words) -> tuple[list[Item], int, str] | None:
    """The one note titled for the thing that lists it with prices; two such notes are no one list."""
    held = [row for row in _lists(session, about, now, words) if set(words(study.note_title(row[2]))) == set(about)]
    return held[0] if len(held) == 1 else None


def _all(m: re.Match, session: Session, now: datetime, words: ask_claim.Words) -> Said | None:
    about = words(m["what"] or m["held"])
    if (held := _titled(session, about, now, words)) is None:
        return None
    items, note_id, content = held
    lines = "\n".join(f"- {realise.opening(line)}" for line in dict.fromkeys(re.sub(r"^\s*(?:[-*+]|\d+\.)\s+", "", i[2]) for i in items))
    return f"{realise.count_word(len(items)).capitalize()}, {ask_focus._cited(note_id, content)}:\n\n{lines}", note_id, " ".join(about)  # noqa: SLF001


def _many(m: re.Match, session: Session, now: datetime, words: ask_claim.Words) -> Said | None:
    """"How many subscriptions do I have" over a note titled so: three, by name."""
    about = words(m["what"])
    if (held := _titled(session, about, now, words)) is None:
        return None
    items, note_id, content = held
    names = realise.listed([i[0] for i in items])
    return f"{realise.count_word(len(items)).capitalize()}: {names}, {ask_focus._cited(note_id, content)}.", note_id, " ".join(about)  # noqa: SLF001


def _picked(m: re.Match, session: Session, now: datetime, words: ask_claim.Words) -> Said | None:
    about, one = words(m["what"]), words(m["one"])
    found = [(i, note_id, content) for items, note_id, content in _lists(session, about, now, words) for i in items if ask_compare._holds(one, set(words(i[0])))]  # noqa: SLF001
    if len(found) != 1:
        return None
    item, note_id, content = found[0]
    per = re.match(r"\s*((?:a|an|per|each)\s+(?:square |cubic )?\w+)", item[2][item[2].find(item[1].shown) + len(item[1].shown):])
    return f"{item[1].shown}{' ' + per[1] if per else ''} for {item[0]}: {_cite(item, note_id, content)}.", note_id, " ".join(one)


def _stay(sentence: str, now: datetime) -> int | None:
    """The nights between the two days a sentence gives, when it gives one such pair."""
    spans = [s.value for s in recognise.recognise(sentence, now=now) if s.rank == 0 and s.kind == "range" and isinstance(s.value, tuple)]
    if len(spans) != 1 or not all(isinstance(d, date) for d in spans[0][:2]):
        return None
    first, last = (d.date() if isinstance(d, datetime) else d for d in spans[0][:2])
    return (last - first).days or None


def _nights(m: re.Match, session: Session, now: datetime, words: ask_claim.Words) -> Said | None:
    about = [w for w in words(m["what"]) if w not in words("trip")]
    found, told = [], []
    night = m["unit"].lower().startswith("night")
    for note_id, content, title, sentences in ask_claim.notes(session, words):
        if not ask_compare._holds(about, set(title)):  # noqa: SLF001
            continue
        found += [(nights if night else nights + 1, s, note_id, content) for s in sentences if (nights := _stay(s, now))]
        told += [(n[1], s, note_id, content) for s in sentences if (n := (_TOLD_NIGHTS if night else _TOLD_DAYS).search(s))]
    #: The two days of the whole stay, then the one count a note gives: "four nights" is one stop of "3 to 17 April".
    held = found or told
    if len(held) != 1:
        return None
    count, sentence, note_id, content = held[0]
    unit = "night" if night else "day"
    return f"{str(count).capitalize()} {unit}{'' if str(count).lower() in ('1', 'one', 'a') else 's'}: {ask_focus.quoted(sentence)}, {ask_focus._cited(note_id, content)}.", note_id, " ".join(about)  # noqa: SLF001


def said(session: Session, question: str, now: datetime, words: ask_claim.Words) -> Said | None:
    """(the answer, the note it quotes, what was asked about), else None."""
    asked = " ".join((question or "").split())
    for pattern, reader in ((_PICK, _picked), (_MANY, _many), (_WHICH, _most), (_NAMED, _most), (_NIGHTS, _nights), (_ALL, _all)):
        if m := pattern.match(asked):
            return reader(m, session, now, words)
    return None
