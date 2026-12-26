"""Code asked about with no "write me": one reader finds the language or tool wherever it is named, and the task (L-chat-8402).

`data/general_code.txt` is the table. An entry holds the cues that must all be said, the piece, what it does, and a check the
tests run. `<<name|usual>>` in a piece is filled from the ask when it names the thing, else the usual one is written. Nothing
is filtered, renamed or narrowed that the ask did not say.
"""

from __future__ import annotations

import functools
import re
from dataclasses import dataclass
from pathlib import Path

_TABLE = Path(__file__).parent / "data" / "general_code.txt"

_LANGUAGES = {name: re.compile(said) for name, said in {
    "python": r"\bpython\b|\bpy\b|\bpandas\b|\bpip\b",
    "javascript": r"\bjavascript\b|\bjs\b|\bnode(?:\.?js)?\b|\btypescript\b|\breact\b|\bbrowser console\b",
    "sql": r"\bsql\b|\bsqlite\b|\bpostgres(?:ql)?\b|\bmysql\b|\bdatabase\b|\bquery\b",
    "bash": r"\bbash\b|\bshell\b|\bterminal\b|\blinux\b|\bubuntu\b|\bcommand[- ]line\b|\bunix\b|\bchmod\b|\bsudo\b|\bssh\b",
    "excel": r"\bexcel\b|\bspreadsheet\b|\bgoogle sheets?\b|\bsheets\b|\bformula\b|\bvlookup\b|\bxlookup\b|\bsumif\b|\bcountif\b|#(?:n/a|ref!|value!|div/0!|name\?|spill!)|\bpivot table\b",
    "regex": r"\bregex(?:p)?\b|\bregular expression\b",
    "git": r"\bgit\b|\bgithub\b|\bgitlab\b|\bdetached head\b|\bmerge conflict\b",
    "css": r"\bcss\b|\bhtml\b|\bdiv\b|\bflexbox\b|\bweb ?page\b|\bwebsite\b|\bstylesheet\b",
}.items()}

#: Languages the table holds nothing for: no answer is better than the wrong language's.
_OTHER = re.compile(r"\bjava\b|\bc\+\+|\bc#|\brust\b|\bgolang\b|\bruby\b|\bphp\b|\bswift\b|\bkotlin\b|\bpowershell\b|\bin c\b|\br studio\b")

#: Said of their own record, or of code as a thing in their life and not a task.
_NOT_A_TASK = re.compile(r"\bmy notes?\b|\bnotebook\b|\b(?:in|to|from) my (?:tasks?|notes?|list)\b|\bdid (?:i|we|\w+)\b|\b(?:i|we) (?:wrote|saved|said|noted|told)\b|\bwhen (?:did|was|is)\b|\bremind me\b|\bshow me my\b|\bmeeting\b|\bcourse\b|\bwent well\b")

_PATH = r"(?<![\w.])(~/[\w.\-/]*[\w/]|/(?:[\w.\-]+/)+[\w.\-]*|/(?:var|etc|home|tmp|usr|opt|srv)\b[\w.\-/]*)"
#: What an ask can name, and how it is picked out. The first group found is the value.
_SLOTS: dict[str, str] = {
    "file": r"\b([\w-]+\.(?:csv|jsonl?|txt|log|xlsx|py|js|md|html|yaml|yml|ini|db))\b",
    "path": _PATH,
    "ext": r"(?<![\w])\*?\.([a-z][a-z0-9]{1,4})\b(?! file\.)",
    "port": r"\bport (\d{2,5})\b",
    "n": r"\b(?:top|first|last|than|over|above|older than) (\d+)\b",
    "days": r"\b(\d+) days?\b",
    "seconds": r"\b(\d+(?:\.\d+)?) ?(?:s|secs?|seconds?)\b",
    "branch": r"\bbranch (?:called |named )([\w./-]+)",
    "word": r"\b(?:for the word|the word|containing|contains|mentions?|for the text) [\"']?([\w-]+)",
    "table": r"\b(?:in|from) (?:the |a |my )?([a-z_]+) table\b|\b([a-z_]+) table\b",
    "column": r"\b([a-z_]+) column\b|\bcolumn (?:called |named )([a-z_]+)",
    "letter": r"\bcolumn ([a-z])\b",
    "over": r"\b(?:over|above|more than|greater than|bigger than) (\d+(?:\.\d+)?)\b",
    "pct": r"(\d+(?:\.\d+)?) ?(?:%|percent\b|per cent\b)",
    "group": r"['\"\u2018\u201c]([a-z][\w ]{0,30}?)['\"\u2019\u201d](?: (?:category|department|team|group))?",
    "name": r"\b(?:file|folder|script) (?:called|named) [\"']?([\w.-]+)",
    "toext": r"\b(?:to|into|as) (?:a )?\*?\.([a-z][a-z0-9]{1,4})\b",
    "list": r"\[ ?(\d+(?: ?, ?\d+)+) ?\]",
    "year": r"\b(?:in|for|during) (20\d\d)\b",
}
#: Words that stand before "table" and name no table.
_NOT_A_NAME = frozenset("the a an my this that pivot new another each every one two same whole html data lookup times hash".split())
#: Tables given with their columns: "customers(id, name)".
_GIVEN = re.compile(r"\b([a-z_]+) ?\(([a-z_]+(?:, ?[a-z_]+)*)\)")


@dataclass(frozen=True)
class Entry:
    ident: str
    lang: str
    needs: tuple[re.Pattern, ...]
    nots: tuple[re.Pattern, ...]
    code: str
    say: str
    check: str = ""


def _entry(block: str) -> Entry:
    head, _, rest = block.partition("\n")
    lang, ident = head.split()
    lines = rest.split("\n")
    needs, nots, at = [], [], 0
    while at < len(lines) and lines[at][:2] in ("? ", "! "):
        (needs if lines[at][0] == "?" else nots).append(re.compile(lines[at][2:]))
        at += 1
    body, _, tail = "\n".join(lines[at:]).partition("\n===\n")
    if not tail and body.startswith("===\n"):
        body, tail = "", body[4:]
    say, _, check = tail.partition("\n%%%\n")
    return Entry(ident, lang, tuple(needs), tuple(nots), body.strip("\n"), say.strip(), check.strip("\n"))


@functools.lru_cache(maxsize=1)
def entries() -> tuple[Entry, ...]:
    try:
        held = _TABLE.read_text(encoding="utf-8")
    except OSError:
        return ()
    return tuple(_entry(block) for block in held.split("\n@@ ")[1:])


def languages(low: str) -> set[str]:
    return {name for name, said in _LANGUAGES.items() if said.search(low)}


def _fits(entry: Entry, low: str, named: set[str]) -> tuple[int, int] | None:
    """(how many cues, how much they cover), or None when the entry is not the one asked. "any" needs no language named:
    its cues are words only code says ("detached head", "cors")."""
    if entry.lang != "any" and entry.lang not in named:
        return None
    found = [said.search(low) for said in entry.needs]
    if not all(found) or any(said.search(low) for said in entry.nots):
        return None
    return len(found), sum(len(m[0]) for m in found)


def find(low: str) -> Entry | None:
    """The entry whose cues the ask says most of."""
    if _NOT_A_TASK.search(low) or _OTHER.search(low) or len(low) > 600:
        return None
    named = languages(low)
    fits = [(fit, -at, entry) for at, entry in enumerate(entries()) if (fit := _fits(entry, low, named))]
    return max(fits, key=lambda fit: fit[:2])[2] if fits else None


def _given(low: str) -> dict[str, str]:
    """"customers(id, name) and orders(id, customer_id)": the two tables, the key of the first and the column that points to it."""
    tables = [(m[1], [c.strip() for c in m[2].split(",")]) for m in _GIVEN.finditer(low) if m[1] not in ("count", "sum", "avg", "max", "min", "varchar")]
    if not tables:
        return {}
    first, columns = tables[0]
    said = {"table": first, "t1": first, "key": columns[0], "shown": ", ".join(f"a.{c}" for c in columns)}
    if len(tables) > 1:
        other, theirs = tables[1]
        said["t2"] = other
        said["fk"] = next((c for c in theirs if c.startswith(first.rstrip("s")) and c != "id"), theirs[-1])
    return said


def values(low: str) -> dict[str, str]:
    said = {}
    for name, pattern in _SLOTS.items():
        if found := re.search(pattern, low):
            value = next(g for g in found.groups() if g)
            if not (name in ("table", "column") and value in _NOT_A_NAME):
                said[name] = value
    if found := re.search(r"\b(first|second|third|fourth|fifth|1st|2nd|3rd|4th|5th) column\b", low):
        at = ("first", "second", "third", "fourth", "fifth", "1st", "2nd", "3rd", "4th", "5th").index(found[1]) % 5
        said["colindex"], said["colnumber"] = str(at), str(at + 1)
    if "year" in said:
        said["nextyear"] = str(int(said["year"]) + 1)
    said.update(_given(low))
    for _table, columns in _GIVEN.findall(low):  # the columns they listed say which holds the money and which the day
        names = [c.strip() for c in columns.split(",")]
        said.update({slot: name for slot, wanted in (("amount", r"total|amount|price|value|spend"), ("when", r"_at$|date|_on$"))
                     if (name := next((c for c in names if re.search(wanted, c)), ""))})
    return said


_SLOT = re.compile(r"<<(\w+)(?::(\w+))?\|([^<>]*)>>")


def _put(found: re.Match, said: dict[str, str]) -> str:
    value = said.get(found[1])
    if value is None:
        return found[3]
    if found[2] == "upper":
        return value.upper()
    if found[2] == "ms":
        return str(int(float(value) * 1000))
    return value


def filled(piece: str, said: dict[str, str]) -> str:
    return _SLOT.sub(lambda m: _put(m, said), piece)


_FENCE = {"excel": "", "regex": "text", "css": "css", "git": "bash", "any": ""}


#: A value given to show the shape wanted ("a date like 2024-03-15"): no piece has to hold it.
_EXAMPLE = re.compile(r"\b(?:like|such as|e\.?g\.?|for example) \S+")
_NAMED = re.compile(r"\btable(?: is| called| named)? ([a-z_]+)\b|\b([a-z]+_[a-z_]+) column\b|\bcolumn (?:called |named )([a-z_]+)")
_NOT_NAMES = frozenset("with and of in is are to for that has a an the called named".split())


def code(low: str) -> str | None:
    """The answer in Markdown for a task the table holds, or None."""
    if (entry := find(low)) is None:
        return None
    said = values(low)
    if not entry.code:
        return filled(entry.say, said)
    piece = filled(entry.code, said)
    fence = _FENCE.get(entry.lang, entry.lang)
    if piece.startswith("<"):
        fence = "html"
    elif entry.lang == "css" and piece.startswith(("const ", "document.")):
        fence = "javascript"
    label = "Formula:\n\n" if entry.lang == "excel" else "Pattern:\n\n" if entry.lang == "regex" else ""
    made = f"{label}```{fence}\n{piece}\n```\n\n{filled(entry.say, said)}"
    return made if _uses(low, made) else None


def _uses(low: str, made: str) -> bool:
    """A function asked for is given, and every number, column and table the ask names is in the piece: else the writer
    that fills them in answers."""
    if re.search(r"\bfunction\b", low) and not re.search(r"\bdef |\bfunction\b|=>", made):
        return False
    named = [name for found in _NAMED.finditer(low) for name in found.groups() if name and name not in _NOT_NAMES]
    said = made.lower()
    return all(n in said for n in re.findall(r"(?<![\w.])\d+(?![\w.])", _EXAMPLE.sub("", low))) and all(name in said for name in named)
