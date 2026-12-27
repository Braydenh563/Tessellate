"""A document's references written as words, for a file no other program needs this app for.

The twin of `frontend/js/documents-refs.js`, whose header says what each line means; both answer to
`tests/fixtures/references.json`. Captions are numbered ("Figure 2: Words"), a `[[#^id]]` with no words of its own says
what it points at, the drawn lists are written as plain lists, and index marks go.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field

from tessellate.core import citations

_ID = r"[A-Za-z0-9][A-Za-z0-9-]{0,31}"
_AT_END = re.compile(rf"(?:^|[ \t])\^({_ID})[ \t]*$")
_CAPTION = re.compile(r"(Figure|Table):[ \t]+(?=\S)")
_LIST = re.compile(r" {0,3}\[(toc|list of figures|list of tables|index|bibliography:[^\]\n]*)\][ \t]*$", re.I)
_HEADING = re.compile(r" {0,3}(#{1,6})[ \t]+(?=\S)")
_ITEM = re.compile(r"^([ \t]*)(?:([-*+])|(\d{1,9})[.)]|([a-z]{1,9})\.)[ \t]+(?=\S)")
_RULE = re.compile(r" {0,3}([-*_])(?:[ \t]*\1){2,}[ \t]*$")
_MARK = re.compile(r"%%index:([^%\n]*?)%%")
_GONE = re.compile(r"[ \t]?%%index:[^%\n]*%%")
_REF = re.compile(rf"(?<!!)\[\[#\^({_ID})\]\]")
_ANY = re.compile(r"^(?:Figure|Table):[ \t]|\[\[#\^|%%index:|^ {0,3}\[(?:toc\]|list of |index\]|bibliography:)", re.I | re.M)
_EDGE = re.compile(r"^\s*(`{3,}|~{3,})")
_CODE = re.compile(r"`[^`\n]*`")
_DEFINITION = re.compile(r"\[@([^\]\s]{1,40})\]:")
MISSING = "Reference not found"


@dataclass
class _Found:
    """`ids` is what each `^id` reads (None for a plain block); `captions` are (kind, number, words, line)."""

    ids: dict[str, str | None] = field(default_factory=dict)
    captions: dict[int, tuple[str, int, str]] = field(default_factory=dict)
    headings: list[tuple[int, str]] = field(default_factory=list)
    marks: list[tuple[str, str, str]] = field(default_factory=list)
    lists: dict[int, tuple[str, list[str]]] = field(default_factory=dict)


def _unclosed(title: str) -> str:
    """A heading's words without the hashes that close it ("Plan ##"), as string work: no pattern runs over the gap."""
    bare = title.rstrip(" \t")
    words = bare.rstrip("#")
    return words.rstrip() if words != bare and words != words.rstrip() else title


def _blank(match: re.Match[str]) -> str:
    return " " * len(match.group(0))


def _masked(lines: list[str]) -> list[str]:
    """The lines with code and the properties blanked, every position kept."""
    fence = ""
    fm = bool(lines) and lines[0] == "---"
    out = []
    for index, line in enumerate(lines):
        if fm:
            fm = not (index and line.strip() == "---")
            out.append(" " * len(line))
            continue
        edge = _EDGE.match(line)
        if edge and (not fence or edge.group(1)[0] == fence):
            fence = "" if fence else edge.group(1)[0]
            out.append(" " * len(line))
        else:
            out.append(" " * len(line) if fence else _CODE.sub(_blank, line))
    return out


_WORD_STEPS = (
    (_AT_END, ""),
    (re.compile(r"%%[^\n]*?%%|\[\^[^\]\s]{1,200}\]|\[-?@[^\]\n]{0,300}\](?!\()"), ""),
    (re.compile(r"!?\[\[(?:[^\[\]|]*\|)?([^\[\]]*)\]\]"), r"\1"),
    (re.compile(r"!?\[([^\[\]]*)\]\([^()]*\)"), r"\1"),
    (re.compile(r"==|\*|`|~~|(?<![^\W_])_|_(?![^\W_])"), ""),
    (re.compile(r"\s+"), " "),
)


def _words(line: str) -> str:
    """A line's words as a list or a reference reads them: no id, mark, note, citation or Markdown."""
    for pattern, with_ in _WORD_STEPS:
        line = pattern.sub(with_, line)
    return line.strip()


_ROMAN = (
    ("m", 1000), ("cm", 900), ("d", 500), ("cd", 400), ("c", 100), ("xc", 90), ("l", 50), ("xl", 40), ("x", 10), ("ix", 9), ("v", 5), ("iv", 4), ("i", 1),
)


def nth(kind: str, n: int) -> str:
    """The nth letter ("a", then "aa" after "z") or roman numeral, as `mdList.nth` writes it."""
    out = ""
    if kind == "a":
        while n > 0:
            n, left = divmod(n - 1, 26)
            out = chr(97 + left) + out
        return out
    for letters, value in _ROMAN:
        while n >= value:
            out, n = out + letters, n - value
    return out


def _listed(stack: list[list], found: re.Match[str]) -> str:
    """One list line into the stack of open lists ([indent, kind, n]), and its label ("3", "2.b"), or "" for a bullet."""
    indent = len(found.group(1).replace("\t", "    "))
    while stack and indent < stack[-1][0] - 1:
        stack.pop()
    top = stack[-1] if stack else None
    near = top is not None and indent <= top[0] + 1
    kind = _kind(found, top[1] if near else "")
    if near and top[1] == kind:
        top[2] += 1
    else:
        if near:
            stack.pop()
        stack.append([indent, kind, int(found.group(3)) if found.group(3) else 1])
    return "" if found.group(2) else _label(stack)


def _kind(found: re.Match[str], beside: str) -> str:
    """A bullet's mark, "1", or a lettered or roman kind; `beside` is the kind of the list this line continues."""
    if not found.group(4):
        return found.group(2) or "1"
    if beside in ("a", "i"):
        return beside
    return "i" if found.group(4) == "i" else "a"


def _label(stack: list[list]) -> str:
    return ".".join(nth(k, n) if k in "ai" else str(n) for _, k, n in stack if k not in "-*+")


def _scan(lines: list[str], hidden: list[str]) -> _Found:
    out = _Found()
    count = {"Figure": 0, "Table": 0}
    stack: list[list] = []
    section = ""
    for index, line in enumerate(hidden):
        if not line.strip():
            continue
        raw = lines[index]
        item = _ITEM.match(line)
        label = None
        if item and not _RULE.match(line):
            label = _listed(stack, item) or None
        elif not stack or line[0] not in " \t":
            stack.clear()
        heading = _HEADING.match(line)
        if heading:
            section = _words(_unclosed(_AT_END.sub("", raw[heading.end() :])))
            out.headings.append((len(heading.group(1)), section))
            reads: str | None = section
        else:
            reads = _other(out, index, line, raw, count) or label
        at_end = _AT_END.search(line)
        if at_end:
            out.ids.setdefault(at_end.group(1), reads)
        _marked(out, line, section)
    return out


def _other(out: _Found, index: int, line: str, raw: str, count: dict[str, int]) -> str | None:
    """A caption or a list line into `out`; what a caption reads, else nothing."""
    if caption := _CAPTION.match(line):
        count[caption.group(1)] += 1
        number = count[caption.group(1)]
        out.captions[index] = (caption.group(1), number, _words(raw[caption.end() :]))
        return f"{caption.group(1)} {number}"
    if listing := _LIST.match(line):
        name, _, keys = listing.group(1).partition(":")
        kept = [re.sub(r"^\[?@|\]$", "", key.strip()) for key in keys.split(",")]
        out.lists[index] = (name.lower(), [key for key in kept if key])
    return None


def _marked(out: _Found, line: str, section: str) -> None:
    for mark in _MARK.finditer(line):
        term, _, sub = mark.group(1).partition(",")
        if term.strip():
            out.marks.append((term.strip(), sub.strip(), section))


def _folded(text: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c)).lower()


def _index(found: _Found) -> list[str]:
    entries: dict[str, list] = {}

    def entry(where: dict[str, list], term: str) -> list:
        return where.setdefault(_folded(term), [term, [], {}])

    for term, sub, under in found.marks:
        one = entry(entries, term)
        if sub:
            one = entry(one[2], sub)
        if (under or "the start") not in one[1]:
            one[1].append(under or "the start")

    def said(one: list) -> str:
        return f"{one[0]}: {', '.join(one[1])}" if one[1] else one[0]

    out = []
    for _, one in sorted(entries.items()):
        out.append(f"- {said(one)}")
        out.extend(f"  - {said(sub)}" for _, sub in sorted(one[2].items()))
    return out


def _bibliography(keys: list[str], lines: list[str], style: str) -> list[str]:
    """The entries for those sources only, worded and ordered by the citation plan of a text holding just them."""
    wanted = {found.group(1): line for line in lines if (found := _DEFINITION.match(line)) and found.group(1) in keys}
    planned = citations.plan("\n".join(wanted.values()), style)
    return [f"- {entry}" for _, entry in planned.entries] if planned else []


def with_lists(text: str, lists: list[list[str]]) -> str:
    """Each `[Bibliography: ...]` line, in order, as the entries the page worked out in a style only it can write."""
    if not lists:
        return text
    lines = text.split("\n")
    given = iter(lists)
    out: list[str] = []
    for raw, hidden in zip(lines, _masked(lines), strict=True):
        found = _LIST.match(hidden)
        entries = next(given, None) if found and found.group(1).lower().startswith("bibliography:") else None
        out.extend([raw] if entries is None else [f"- {' '.join(entry.split())}" for entry in entries])
    return "\n".join(out)


def _plain_list(listing: tuple[str, list[str]], found: _Found, lines: list[str], style: str) -> list[str]:
    name, keys = listing
    if name == "toc":
        heads = found.headings
        if heads and heads[0][0] == 1 and sum(level == 1 for level, _ in heads) == 1:
            heads = heads[1:]
        top = min((level for level, _ in heads), default=1)
        return [f"{'  ' * (level - top)}- {words}" for level, words in heads]
    if name == "bibliography":
        return _bibliography(keys, lines, style)
    if name == "index":
        return _index(found)
    kind = "Figure" if name == "list of figures" else "Table"
    return [f"- {kind} {n}{f': {words}' if words else ''}" for k, n, words in found.captions.values() if k == kind]


def written(text: str) -> str:
    """The document with its references written as words."""
    source = text or ""
    if not _ANY.search(source):
        return source
    lines = source.split("\n")
    hidden = _masked(lines)
    found = _scan(lines, hidden)
    style = citations.style_of(source)
    out: list[str] = []
    for index, raw in enumerate(lines):
        #: Chosen sources in an added style are the page's to word: with none given, the line stays as written.
        if index in found.lists and (found.lists[index][0] != "bibliography" or style in citations.STYLES):
            out.extend(_plain_list(found.lists[index], found, lines, style))
            continue
        edits = [(m.start(), m.end(), "") for m in _GONE.finditer(hidden[index])]
        for ref in _REF.finditer(hidden[index]):
            reads = found.ids.get(ref.group(1), MISSING)
            if reads is not None:
                edits.append((ref.start(), ref.end(), reads))
        line = raw
        for start, end, said in sorted(edits, reverse=True):
            line = line[:start] + said + line[end:]
        if index in found.captions:
            kind, number, _ = found.captions[index]
            line = f"{kind} {number}: {_AT_END.sub('', _CAPTION.sub('', line, count=1))}"
        if line != raw and not line.strip():
            continue
        out.append(line)
    return "\n".join(out)
