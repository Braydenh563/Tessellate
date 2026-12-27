"""A document's citations in the style it asks for, for what leaves the app (Markdown, text, Word, a bundle).

The twin of `frontend/js/cite-engine.js`, whose header says how a source is kept: one readable line in the document,
`[@smith-2020]: Smith, Jane; Lee, Kim (2020). "On tiling". In Nature, 12(3), 4-9. <https://doi.org/x>.`, that every
style is written from. Both answer to `tests/fixtures/citations.json` (`tests/test_cite_styles.py`).
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from typing import NamedTuple

from tessellate.core.calendar_words import MONTHS
from tessellate.core.listing import listed as said_as_list

#: Each style and what it calls its list; "numbers" is the numbered notes a document has when it names no style.
STYLES = {"numbers": "", "apa": "References", "apa6": "References", "harvard": "Reference list", "mla": "Works cited", "chicago": "References"}
#: What each is called wherever it is named, with the edition its wording follows (the Guide reads these).
NAMES = {
    "numbers": "Numbered notes", "apa": "APA 7", "apa6": "APA 6", "harvard": "Harvard (Cite Them Right 12)",
    "mla": "MLA 9", "chicago": "Chicago 18 (author-date)",
}
_APA = ("apa", "apa6")

_HEADING = re.compile(r"^#{1,6}\s+(?:references?|reference list|works cited|bibliography)\s*(?:#+\s*)?$", re.I)
_DEFINITION = re.compile(r"^\[@([^\]\s]{1,40})\]:")
_BRACKET = re.compile(r"\[(-?@[^\]\n]{1,300})\](?!\()")
_ITEM = re.compile(r"(-?)@([^\]\s]{1,40}?)(?:, +([^\]\n]{1,60}))?")
_BETWEEN = re.compile(r"(;[ \t]*)(?=-?@)")
_FACTS = re.compile(r"\((\d{4}(?:-\d{2}(?:-\d{2})?)?|n\.d\.)\)\. [\"“]([^\"”]{1,400})[\"”]\.")
_FENCE = re.compile(r"^\s*(?:```|~~~)")
_CODE = re.compile(r"`[^`\n]*`")
_KEPT = re.compile(r" Kept as ([^\n]{1,400})\.$")
_READ = re.compile(r" Accessed (\d{4}-\d{2}-\d{2})\.$")
_URL = re.compile(r" <([^<>\s]{1,2000})>\.?$")
_BARE = re.compile(r" (https?://[^<>\s]{1,2000}?)\.?$")
_DETAIL = re.compile(r", (?=(?:vol|no|pp?|ch|issue)\b|\d)", re.I)
_VOLUME = re.compile(r"^(\d+)(?:\(([^()]{1,12})\))?(?:, ?(?:pp?\. ?)?([a-z]?\d[\w.]*(?: ?[-–] ?[a-z]?\d+)?))?$", re.I)
_PAGES = re.compile(r"^pp?\. ?(\d+(?: ?[-–] ?\d+)?)$", re.I)
_LOCATOR = re.compile(r"^(?:pp?\.? ?)?(\d+(?: ?[-–] ?\d+)?(?:, ?\d+(?: ?[-–] ?\d+)?)*)$", re.I)
_DOI = re.compile(r"//(?:dx\.)?doi\.org/", re.I)
_MLA_MONTHS = ("Jan.", "Feb.", "Mar.", "Apr.", "May", "June", "July", "Aug.", "Sept.", "Oct.", "Nov.", "Dec.")


@dataclass
class Facts:
    """What a source line says; `typed` is a line kept in some other shape, listed as it stands."""

    title: str
    authors: list[str] = field(default_factory=list)
    date: str = ""
    part: bool = False
    where: str = ""
    detail: str = ""
    url: str = ""
    read: str = ""
    kept: str = ""
    typed: str = ""

    @property
    def year(self) -> str:
        return self.date[:4]

    @property
    def is_page(self) -> bool:
        """A web page: an address with no journal round it. A DOI marks a book or a paper kept online."""
        return bool(self.url) and not self.part and not _DOI.search(self.url)


@dataclass
class _Source:
    key: str
    facts: Facts
    people: list[tuple[str, str]]
    letter: str = ""

    @property
    def sort(self) -> tuple[str, str, str, str]:
        named = " ".join(f"{family} {given}" for family, given in self.people)
        named = named or re.sub(r"^(?:the|an?) ", "", self.facts.title, flags=re.I)
        return _plain(named), self.facts.year, _plain(self.facts.title), self.key


def style_of(text: str) -> str:
    """The style named by `citations: apa` in the document's properties (an added style's slug too), else "numbers"."""
    lines = (text or "").split("\n", 200)[:200]
    if not re.match(r"---[ \t]*$", lines[0]):
        return "numbers"
    for line in lines[1:]:
        if re.match(r"---[ \t]*$", line):
            break
        said = re.match(r"citations[ \t]*:[ \t]*[\"']?([a-z0-9-]+)", line, re.I)
        if said:
            return said.group(1).lower()
    return "numbers"


def _defined_as(line: str) -> str:
    """The words a source's line gives after its key."""
    return _DEFINITION.sub("", line, count=1).lstrip(" \t")


def parse(line: str) -> Facts | None:
    """The source line as facts, or None when it is in some other shape."""
    text = (line or "").strip()
    head = _FACTS.search(text)
    if not head:
        return None
    rest = text[head.end() :]

    def take(pattern: re.Pattern[str]) -> str:
        nonlocal rest
        found = pattern.search(rest)
        if not found:
            return ""
        rest = rest[: found.start()]
        return found.group(1).strip()

    kept, read, url = take(_KEPT), take(_READ), take(_URL) or take(_BARE)
    where = re.sub(r"\.$", "", rest.strip())
    part = where.startswith("In ")
    place = where[3:] if part else where
    cut = _DETAIL.search(place)
    detail = place[cut.start() + 2 :] if cut else ""
    volume = _VOLUME.match(detail)
    #: `Sleep, 12(3), 44-59`: a volume and its pages are a journal's, with or without the "In".
    part = part or bool(volume and volume.group(3))
    return Facts(
        title=head.group(2).strip(),
        authors=[name.strip() for name in text[: head.start()].split(";") if name.strip()],
        date="" if head.group(1) == "n.d." else head.group(1),
        part=part,
        where=place[: cut.start()] if cut else place,
        detail=detail,
        url=url,
        read=read,
        kept=kept,
    )


def _loose(line: str) -> Facts:
    """A source typed some other way: named in the sentence by what can be read from it."""
    text = " ".join((line or "").split())
    dated = re.match(r"([^()]{2,80}?)[,.]? \((\d{4})\)", text)
    if dated:
        authors = [re.sub(r",$", "", name).strip() for name in re.split(r"; ?| (?:&|and) ", dated.group(1))]
        return Facts(title=text, authors=authors, date=dated.group(2), typed=text)
    site = re.match(r"<?https?://(?:www\.)?([^/\s>]+)", text, re.I)
    if site:
        return Facts(title=site.group(1), typed=text)
    title = re.sub(r"^!?\[\[([^\]|]+)(?:\|([^\]]+))?\]\].*$", lambda m: m.group(2) or m.group(1), text)
    return Facts(title=re.sub(r"^\[([^\]]+)\]\(.*$", r"\1", title) or "Untitled", typed=text)


def _person(name: str) -> tuple[str, str]:
    family, _, given = name.partition(",")
    return family.strip(), given.strip()


def _plain(text: str) -> str:
    """Letters without their accents, in lower case: the order of the list."""
    kept = "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.category(c).startswith("M"))
    return re.sub(r"[\W_]+", " ", kept.lower()).strip()


def _initials(given: str, gap: str = " ") -> str:
    words = [word for word in re.split(r"[\s.]+", given) if word]
    return gap.join("-".join(f"{bit[0].upper()}." for bit in word.split("-") if bit) for word in words)


def _suffixed(given: str) -> tuple[str, str]:
    """`Martin Luther, Jr.`: what follows the last comma is no given name (`King, M. L., Jr.`)."""
    found = re.match(r"^(.*?),\s*((?:jr|sr)\.?|i{2,3}|iv)$", given, re.I)
    return (found.group(1), found.group(2)) if found else (given, "")


def _inverted(one: tuple[str, str], short: bool = False, gap: str = " ") -> str:
    given, after = _suffixed(one[1])
    return ", ".join(bit for bit in (one[0], _initials(given, gap) if short else given, after) if bit)


def _natural(one: tuple[str, str]) -> str:
    given, after = _suffixed(one[1])
    return " ".join(bit for bit in (given, one[0], after) if bit)


def _stop(text: str) -> str:
    return text if re.search(r"[.?!][\"”']?\*?$", text) else f"{text}."


def _italic(text: str) -> str:
    return f"*{text.replace('*', '')}*" if text else ""


def _ranged(pages: str) -> str:
    return re.sub(r"(\d)\s*-\s*(\d)", r"\1–\2", pages)


def _pp(pages: str) -> str:
    return f"{'pp.' if re.search('[–,]', pages) else 'p.'} {pages}" if pages else ""


def _day(date: str, months: tuple[str, ...], day_first: bool = False) -> str:
    bits = date.split("-")
    if len(bits) < 2 or not 1 <= int(bits[1]) <= 12:
        return f" {int(bits[2])}".strip() if len(bits) > 2 else ""
    name = months[int(bits[1]) - 1]
    if len(bits) < 3:
        return name
    return f"{int(bits[2])} {name}" if day_first else f"{name} {int(bits[2])}"


def _numbered(detail: str) -> tuple[str, str, str] | None:
    """`12(3), 4-9` as volume, issue and pages; None when written some other way."""
    found = _VOLUME.match(detail)
    if found:
        return found.group(1), found.group(2) or "", _ranged(found.group(3) or "")
    pages = _PAGES.match(detail)
    return ("", "", _ranged(pages.group(1))) if pages else None


def _oxford(names: list[str], word: str) -> str:
    """"A, B, & C", and "A, & B": the comma stands before the last name even for two."""
    return ", ".join([*names[:-1], f"{word} {names[-1]}"] if len(names) > 1 else names)


def _apa_names(people: list[tuple[str, str]], six: bool = False) -> str:
    """APA 7 lists 20 names, APA 6 seven; past that the first 19 or six, ". . ." and the last."""
    most, kept = (7, 6) if six else (20, 19)
    names = [_inverted(one, short=True) for one in people]
    if len(names) > most:
        return f"{', '.join(names[:kept])}, . . . {names[-1]}"
    return _oxford(names, "&")


def _harvard_names(people: list[tuple[str, str]]) -> str:
    names = [_inverted(one, short=True, gap="") for one in people]
    return f"{names[0]} *et al.*" if len(names) > 3 else said_as_list(names)


def _mla_names(people: list[tuple[str, str]]) -> str:
    if len(people) > 2:
        return f"{_inverted(people[0])}, et al."
    return _oxford([_inverted(one) if i == 0 else _natural(one) for i, one in enumerate(people)], "and")


def _chicago_names(people: list[tuple[str, str]]) -> str:
    names = [_inverted(one) if i == 0 else _natural(one) for i, one in enumerate(people)]
    return f"{', '.join(names[:3])}, et al." if len(names) > 6 else _oxford(names, "and")


def _some(*parts: str) -> list[str]:
    return [part for part in parts if part]


def _dated(facts: Facts, letter: str, none: str) -> str:
    """The year with its letter, or the style's words for no date."""
    return facts.year + letter if facts.year else none + (f"-{letter}" if letter else "")


def _apa_address(facts: Facts, six: bool) -> str:
    """The address as APA ends an entry: retrieved on a day when undated, "Retrieved from" in APA 6, a DOI bare."""
    if not facts.url:
        return ""
    shown = f"<{facts.url}>"
    if _DOI.search(facts.url):
        #: Both editions give a DOI as https://doi.org/, whichever way it was copied.
        return re.sub(r"^<https?://(?:dx\.)?doi\.org/", "<https://doi.org/", shown, flags=re.I)
    if not facts.date and facts.read:
        return f"Retrieved {_day(facts.read, MONTHS)}, {facts.read[:4]}, from {shown}"
    return f"Retrieved from {shown}" if six else shown


def _apa_where(facts: Facts, names: str, six: bool) -> str:
    n = _numbered(facts.detail)
    tail = facts.detail
    if n:
        volume = _italic(n[0]) + (f"({n[1]})" if n[1] else "") if n[0] else ""
        #: APA 7 names an article number.
        pages = f"Article {n[2]}" if not six and re.match(r"e\d+$", n[2], re.I) else n[2]
        tail = ", ".join(_some(volume, pages if n[0] else _pp(n[2])))
    site = "" if facts.where == names else facts.where
    if facts.part and n and not n[0]:
        #: Pages with no volume are a chapter's.
        return f"In {_italic(site)} ({tail})"
    return ", ".join(_some(_italic(site) if facts.part else site, tail))


def _apa(facts: Facts, people: list[tuple[str, str]], letter: str, six: bool = False) -> list[str]:
    names = _apa_names(people, six)
    #: A numbered volume says which issue it was, so a journal's day is left out.
    said = "" if facts.part and _VOLUME.match(facts.detail) else _day(facts.date, MONTHS)
    when = f"({_dated(facts, letter, 'n.d.')}{f', {said}' if said else ''})."
    title = _stop(facts.title if facts.part else _italic(facts.title))
    where = _apa_where(facts, names, six)
    opening = [_stop(names), when, title] if names else [title, when]
    return [*opening, where and _stop(where), _apa_address(facts, six)]


def _apa6(facts: Facts, people: list[tuple[str, str]], letter: str) -> list[str]:
    return _apa(facts, people, letter, six=True)


def _harvard_where(facts: Facts) -> str:
    n = _numbered(facts.detail)
    tail = facts.detail
    if n:
        tail = ", ".join(_some(n[0] and n[0] + (f"({n[1]})" if n[1] else ""), _pp(n[2])))
    chapter = "in " if n and not n[0] else ""
    return ", ".join(_some(chapter + _italic(facts.where) if facts.part else facts.where, tail))


def _harvard(facts: Facts, people: list[tuple[str, str]], letter: str) -> list[str]:
    names = _harvard_names(people)
    when = f"({(facts.year or 'no date') + letter})"
    title = f"'{facts.title}'" if facts.part else _italic(facts.title)
    where = _harvard_where(facts)
    read = f" (Accessed: {_day(facts.read, MONTHS, True)} {facts.read[:4]})" if facts.read else ""
    opening = f"{names} {when} {title}" if names else f"{title} {when}"
    joined = facts.part and where
    return [
        _stop(f"{opening}, {where}") if joined else _stop(opening),
        "" if joined or not where else _stop(where),
        facts.url and f"Available at: <{facts.url}>{read}.",
    ]


def _short_link(url: str) -> str:
    #: MLA 9 keeps a DOI's https://; other addresses are written without it.
    shown = url if _DOI.search(url) else re.sub(r"^https?://(?:www\.)?", "", url, flags=re.I)
    return f"[{re.sub(r'[][]', '', re.sub(r'/$', '', shown))}]({url})" if url else ""


def _mla(facts: Facts, people: list[tuple[str, str]], _letter: str) -> list[str]:
    names = _mla_names(people)
    quoted = facts.part or facts.is_page
    n = _numbered(facts.detail)
    site = "" if facts.where == names else facts.where
    middle = [n[0] and f"vol. {n[0]}", n[1] and f"no. {n[1]}"] if n else [facts.detail]
    dated = " ".join(_some(_day(facts.date, _MLA_MONTHS, True), facts.year))
    rest = ", ".join(_some(_italic(site) if quoted else site, *middle, dated, _pp(n[2]) if n else "", _short_link(facts.url)))
    title = f'"{_stop(facts.title)}"' if quoted else _stop(_italic(facts.title))
    read = f"Accessed {_day(facts.read, _MLA_MONTHS, True)} {facts.read[:4]}." if facts.read and not facts.date else ""
    return [names and _stop(names), title, rest and _stop(rest), read]


def _chicago_where(facts: Facts) -> str:
    n = _numbered(facts.detail)
    tail = f", {facts.detail}" if facts.detail else ""
    if n:
        tail = (f" {n[0]}" if n[0] else "") + (f" ({n[1]})" if n[1] else "")
        tail += (f"{': ' if n[0] else ', '}{n[2]}") if n[2] else ""
    chapter = "In " if n and not n[0] else ""
    return (chapter + _italic(facts.where) if facts.part else facts.where) + tail


def _chicago(facts: Facts, people: list[tuple[str, str]], letter: str) -> list[str]:
    names = _chicago_names(people)
    when = _dated(facts, letter, "n.d") + "."
    where = _chicago_where(facts)
    title = f'"{_stop(facts.title)}"' if facts.part or facts.is_page else _stop(_italic(facts.title))
    said = "" if facts.part else _day(facts.date, MONTHS)
    read = f"Accessed {_day(facts.read, MONTHS)}, {facts.read[:4]}." if facts.read and not facts.date else ""
    opening = [_stop(names), when, title] if names else [title, when]
    return [*opening, where and _stop(where), said and _stop(said), read, facts.url and f"<{facts.url}>."]


_ENTRY = {"numbers": _apa, "apa": _apa, "apa6": _apa6, "harvard": _harvard, "mla": _mla, "chicago": _chicago}


def _shorten(title: str) -> str:
    words = re.split(r"[:?!.]\s", title)[0].split(" ")
    return " ".join(words[:4] if len(words) > 5 else words)


def _called(one: _Source, style: str, first: bool = False) -> str:
    """What stands for the author in the sentence: the family names, or a short title when nobody is named. APA 6 names
    three to five authors in full the `first` time a source is cited."""
    if not one.people:
        title = _shorten(one.facts.title)
        quoted = one.facts.part or (style not in (*_APA, "harvard") and one.facts.is_page)
        return f'"{title}"' if quoted else _italic(title)
    names = [family for family, _ in one.people]
    most = 3 if style == "harvard" else 5 if style == "apa6" and first else 2
    if len(names) > most:
        return f"{names[0]} {'*et al.*' if style == 'harvard' else 'et al.'}"
    if style in _APA and len(names) > 2:
        return _oxford(names, "&")
    return said_as_list(names, "&" if style in _APA else "and")


def _place(locator: str, style: str) -> str:
    said = " ".join(locator.split())
    page = _LOCATOR.match(said)
    if not page:
        return said
    pages = _ranged(page.group(1))
    return pages if style in ("mla", "chicago") else _pp(pages)


def _mention(one: _Source, quiet: bool, locator: str, style: str, first: bool) -> str:
    at = _place(locator, style) if locator else ""
    name = "" if quiet else _called(one, style, first)
    if style == "mla":
        return " ".join(_some(name, at))
    when = _dated(one.facts, one.letter, "no date" if style == "harvard" else "n.d.")
    said = " ".join(_some(name, when)) if style == "chicago" else ", ".join(_some(name, when))
    return ", ".join(_some(said, at))


def _mask(text: str) -> str:
    """The text with code blanked, every position kept."""
    fenced = False
    lines = []
    for line in text.split("\n"):
        edge = bool(_FENCE.match(line))
        fenced = fenced != edge
        lines.append(" " * len(line) if edge or fenced else _CODE.sub(lambda m: " " * len(m.group(0)), line))
    return "\n".join(lines)


@dataclass
class Plan:
    """`marks` as (from, to, words, keys), `entries` as (key, Markdown), and the lines that define a source."""

    style: str
    heading: str
    marks: list[tuple[int, int, str, list[str]]]
    entries: list[tuple[str, str]]
    lines: list[tuple[int, int]]


def _letters(listed: list[_Source], style: str) -> None:
    """Two sources that would read the same in the sentence get a letter each, in the order of the list."""
    if style in ("mla", "numbers"):
        return
    same: dict[tuple[str, str], list[_Source]] = {}
    for one in listed:
        same.setdefault((_called(one, style), one.facts.year), []).append(one)
    for group in same.values():
        if len(group) > 1:
            for index, one in enumerate(group):
                one.letter = chr(97 + index % 26)


def _defined(body: str, masked: str) -> tuple[dict[str, _Source], list[tuple[int, int]]]:
    """Every source the text defines, by key (the first line for a key wins), and where the lines stand."""
    sources: dict[str, _Source] = {}
    lines: list[tuple[int, int]] = []
    at = 0
    for line in masked.split("\n"):
        found = _DEFINITION.match(line)
        if found:
            lines.append((at, at + len(line)))
            words = _defined_as(body[at : at + len(line)])
            facts = parse(words) or _loose(words)
            sources.setdefault(found.group(1), _Source(found.group(1), facts, [_person(name) for name in facts.authors]))
        at += len(line) + 1
    return sources, lines


def _grouped(
    text: str, found: list[_Cite], sources: dict[str, _Source], style: str, order: list[str]
) -> list[tuple[int, int, str, list[str]]]:
    """The citations in the text, those side by side as one: `(Lee, 2020; Walker, 2017)`.

    APA has them in the list's order and Harvard the earliest first; Chicago and MLA leave the order to the writer.
    """
    groups: list[tuple[int, int, list[tuple[str, str]], list[str]]] = []
    cited: set[str] = set()
    for m in found:
        key = m.key
        said = (key, _mention(sources[key], m.quiet, m.locator, style, key not in cited))
        cited.add(key)
        #: A space typed between two is still one place in the sentence.
        if groups and not text[groups[-1][1] : m.start].strip(" \t"):
            start, _, before, keys = groups[-1]
            groups[-1] = (start, m.end, [*before, said], [*keys, key])
        else:
            groups.append((m.start, m.end, [said], [key]))
    marks = []
    for start, end, said, keys in groups:
        if style in _APA:
            said = sorted(said, key=lambda one: order.index(one[0]))
        elif style == "harvard":
            said = sorted(said, key=lambda one: (sources[one[0]].facts.year or "9999", order.index(one[0])))
        words = "; ".join(text for _, text in said if text)
        marks.append((start, end, f"({words})" if words else "", keys))
    return marks


def _listed(found: list[_Cite], sources: dict[str, _Source], style: str) -> list[_Source]:
    """The list's sources in its order, lettered where two would read alike: the cited ones, or all when none is."""
    listed = [sources[key] for key in dict.fromkeys(m.key for m in found)] or list(sources.values())
    if style != "numbers":
        listed.sort(key=lambda one: one.sort)
    _letters(listed, style)
    return listed


class _Cite(NamedTuple):
    start: int
    end: int
    quiet: bool
    key: str
    locator: str


def _found(masked: str, sources: dict[str, _Source], taken: set[int]) -> list[_Cite]:
    """Each citation of a defined source: `[@key]`, or Pandoc's `[@a, p. 3; -@b]`, whose items' spans meet and cover
    the bracket. One key with no source leaves its bracket as typed."""
    found: list[_Cite] = []
    for bracket in _BRACKET.finditer(masked):
        parts = _BETWEEN.split(bracket.group(1))
        items = [_ITEM.fullmatch(part) for part in parts[::2]]
        if bracket.start() in taken or not all(item and item.group(2) in sources for item in items):
            continue
        starts = [bracket.start()]
        at = bracket.start() + 1
        for i in range(0, len(parts) - 1, 2):
            at += len(parts[i]) + len(parts[i + 1])
            starts.append(at)
        ends = [*starts[1:], bracket.end()]
        found += [_Cite(a, b, bool(m.group(1)), m.group(2), m.group(3) or "") for a, b, m in zip(starts, ends, items, strict=True)]
    return found


def plan(text: str, style: str | None = None) -> Plan | None:
    """The whole answer for a text, or None when it defines no source."""
    body = text or ""
    if "[@" not in body:
        return None
    style = style or style_of(body)
    if style not in STYLES:
        return None  #: an added style: only the page can write it (design 3)
    masked = _mask(body)
    sources, lines = _defined(body, masked)
    if not sources:
        return None
    starts = {start for start, _ in lines}
    found = _found(masked, sources, starts)
    listed = _listed(found, sources, style)
    return Plan(
        style=style,
        heading=STYLES[style],
        marks=_grouped(body, found, sources, style, [one.key for one in listed]),
        entries=[(one.key, one.facts.typed or " ".join(_some(*_ENTRY[style](one.facts, one.people, one.letter)))) for one in listed],
        lines=lines,
    )


def _paged(found: list[_Cite], taken: set[str]) -> dict[str, dict[str, str]]:
    """Each page a source is cited at, with the note it gets: `{key: {"p. 47": note}}`."""
    notes: dict[str, dict[str, str]] = {}
    for m in found:
        place = _place(m.locator, "apa") if m.locator else ""
        if not place or place in notes.setdefault(m.key, {}):
            continue
        said = re.sub(r"[^\w]+|_+", "", place)
        stem = f"{m.key[:24]}-{said[:12]}"
        note, n = stem, 2
        while note in taken:
            note, n = f"{stem}-{n}", n + 1
        taken.add(note)
        notes[m.key][place] = note
    return notes


def _notes_of(line: str, paged: dict[str, dict[str, str]], said: list[str]) -> list[tuple[str, str]]:
    """The notes one source's line becomes, `(name, words)`: itself, and one for each page of it that is cited."""
    found = _DEFINITION.match(line)
    key, text = found.group(1), _defined_as(line)
    facts = parse(text)
    if facts:
        text = " ".join(_some(*_apa(facts, [_person(name) for name in facts.authors], "")))
    places = paged.pop(key, {})
    whole = [(key, text)] if key in said or not places else []
    stem = text.removesuffix(".")
    return whole + [(note, f"{stem}, {place.removesuffix('.')}.") for place, note in places.items()]


def _as_notes(body: str, planned: Plan) -> str:
    """Numbered notes in a file, where nothing can stand inside a note's number: each page cited is a note of its own
    that ends with the page. A source cited only by its pages needs no note without one."""
    masked = _mask(body)
    starts = {start for start, _ in planned.lines}
    sources, _ = _defined(body, masked)
    found = _found(masked, sources, starts)
    paged = _paged(found, set(sources))
    said = [paged[m.key][_place(m.locator, "apa")] if m.locator else m.key for m in found]
    notes = [note for start, end in planned.lines for note in _notes_of(body[start:end], paged, said)]
    #: The notes stand in the order they are cited, over the lines the sources were typed on.
    first = {note: index for index, note in reversed(list(enumerate(said)))}
    notes.sort(key=lambda one: first.get(one[0], len(said)))
    listed = [f"[^{note}]: {text}" for note, text in notes]
    last = len(planned.lines) - 1
    edits = [(m.start, m.end, f"[^{note}]") for m, note in zip(found, said, strict=True)]
    edits += [(start, end, "\n".join(listed[i : i + 1] if i < last else listed[i:])) for i, (start, end) in enumerate(planned.lines)]
    return _spliced(body, edits)


def _pad(body: str, start: int) -> str:
    """Words in brackets stand a space from the word before, however close the mark was typed."""
    return " " if start and not re.match(r"[\s(\[{\"'“‘\u2014–-]", body[start - 1]) else ""


def _spliced(text: str, edits: list[tuple[int, int, str]]) -> str:
    """The text with each `(from, to, words)` put in place of what stands there."""
    out: list[str] = []
    at = 0
    for start, end, words in sorted(edits):
        out += [text[at:start], words]
        at = end
    return "".join([*out, text[at:]])


def list_at(lines: list[str]) -> tuple[int, int] | None:
    """The last heading a reference list goes under, and the first line after the list that stands there now."""
    masked = _mask("\n".join(lines)).split("\n")
    head = next((i for i in range(len(masked) - 1, -1, -1) if _HEADING.match(masked[i])), None)
    if head is None:
        return None
    end = head + 1
    while end < len(lines) and (not lines[end].strip() or re.match(r"^\d+\.\s", lines[end])):
        end += 1
    return head, end


def _unnamed(text: str) -> str:
    """The properties without the style's name, which has done its work once the citations are written; none left, no block."""
    block = re.match(r"^---[ \t]*\n(.*?)^---[ \t]*(?:\n|\Z)", text, re.S | re.M)
    if not block:
        return text
    kept = re.sub(r"^citations[ \t]*:.*\n", "", block.group(1), count=1, flags=re.I | re.M)
    if kept == block.group(1):
        return text
    rest = text[block.end() :]
    return f"---\n{kept}---\n{rest}" if kept.strip() else rest.lstrip("\n")


def _written(body: str, edits: list[tuple[int, int, str]], defined: list[tuple[int, int]], heading: str, entries: list[str]) -> str:
    """`body` with each mark's words put in, the source lines taken out and the list under its heading."""
    out: list[str] = []
    at = 0
    for start, end, words in sorted([*edits, *((start, end, "\x00") for start, end in defined)]):
        out += [body[at:start], words]
        at = end
    lines = [line for line in "".join([*out, body[at:]]).split("\n") if "\x00" not in line]
    listed = "\n\n".join(entries)
    #: A footnote style with no bibliography has notes and no list.
    if not listed:
        return "\n".join(lines).rstrip() + "\n"
    found = list_at(lines)
    if found is None:
        return "\n".join(lines).rstrip() + f"\n\n## {heading}\n\n{listed}\n"
    head, end = found
    rest = "\n".join(lines[end:]).rstrip()
    return "\n".join(lines[: head + 1]) + f"\n\n{listed}\n" + (f"\n{rest}\n" if rest else "")


def _spans(source: str, marks: list[tuple[int, int, str]]) -> list[tuple[int, int, str]]:
    """The page's marks, counted in UTF-16 as a browser counts, as places in `source`; a ValueError when one is not a citation."""
    encoded = source.encode("utf-16-le", "surrogatepass")
    found: list[tuple[int, int, str]] = []
    last = 0
    for start, end, words in marks:
        if not last <= start < end <= len(encoded) // 2:
            raise ValueError("out of order")
        a = len(encoded[: 2 * start].decode("utf-16-le", "replace"))
        b = a + len(encoded[2 * start : 2 * end].decode("utf-16-le", "replace"))
        said = source[a:b]
        if not (said.startswith("[") and said.endswith("]") and "@" in said) or "\n" in words:
            raise ValueError("not a citation")
        found.append((a, b, words))
        last = end
    return found


def worded(source: str, marks: list[tuple[int, int, str]], entries: list[str], heading: str, notes: list[str]) -> str | None:
    """A document in an added style, written with the wording the page worked out (only the page runs those styles).

    None when the document's style is one this file writes itself, or it cites nothing: the wording is then not used."""
    if style_of(source) in STYLES or "[@" not in source:
        return None
    _, lines = _defined(source, _mask(source))
    if not lines:
        return None
    spans = _spans(source, marks)
    if any(start < line_end and line_start < end for start, end, _ in spans for line_start, line_end in lines):
        raise ValueError("a source line")
    title = " ".join(heading.split()) or "References"
    written = _unnamed(_written(source, spans, lines, title, [" ".join(entry.split()) for entry in entries]))
    return written + "".join(f"\n[^csl-{index}]: {' '.join(note.split())}\n" for index, note in enumerate(notes, 1))


def for_export(text: str) -> str:
    """The document with its citations written out, as Read view shows them: a file no other program needs a key for."""
    body = _unnamed(text or "")
    planned = plan(body, style_of(text))
    if planned is None:
        return text or ""
    if planned.style == "numbers":
        return _as_notes(body, planned)
    edits = [(start, end, _pad(body, start) * bool(words) + words) for start, end, words, _ in planned.marks]
    return _written(body, edits, planned.lines, planned.heading, [entry for _, entry in planned.entries])
