"""Small, common pieces of code from a table, only when the table holds the task (L-chat-8402)."""

from __future__ import annotations

import re

from tessellate.core.calendar_words import DAYS_IN
from tessellate.ai import composer_code_said
from tessellate.ai.composer_draft_letters import Ask
from tessellate.ai.composer_draft_verse import tables

_LANGUAGES = (
    ("python", r"\bpython\b|\bpy\b"),
    ("javascript", r"\bjavascript\b|\bjs\b|\bnode\b"),
    ("sql", r"\bsql\b|\bdatabase query\b"),
    ("html", r"\bhtml\b|\bcss\b|\bweb ?page\b|\bdiv\b"),
    ("bash", r"\bbash\b|\bshell\b|\bterminal\b|\bcommand line\b|\bcommand to\b|\bgit\b"),
    ("excel", r"\bexcel\b|\bspreadsheet\b|\bgoogle sheets?\b|\bformula\b|\bsumif\b|\bvlookup\b|\bcountif\b"),
    ("regex", r"\bregex\b|\bregexp\b|\bregular expression\b"),
)
#: Languages the table has nothing for: better no answer than the wrong language.
_OTHER = r"\bjava\b|\bc\+\+|\bc#|\brust\b|\bgolang\b|\bruby\b|\bphp\b|\bswift\b|\bkotlin\b|\btypescript\b|\bin c\b"
_CUE = (
    r"\b(?:code|function|script|snippet|program|formula|query|loop|method|command|regex|regexp|regular "
    r"expression|git|html|css|sql|python|javascript|js|bash|excel|sumif|vlookup|countif|fizz ?buzz|button|div)\b"
)
_FENCE = {"excel": "", "regex": "text", "html": "html"}
_LABEL = {"excel": "Formula", "regex": "Pattern"}


def language(ask: Ask) -> str:
    named = [name for name, pattern in _LANGUAGES if ask.has(pattern)]
    # Regex and SQL are the thing wanted even when the program using them is named too.
    return next((n for n in ("regex", "sql", "excel") if n in named), named[0] if named else "")


#: Words of an ask that say nothing of which piece it wants.
_NOT_TELLING = frozenset("a an the to of in on for from with my me i we that this it is are be and or how do does can could you please write make give show need want using code function script snippet "
                         "program formula query command method one line some all every each each then into by so when which what if python javascript js sql bash html css excel git regex sheet sheets cell cells "
                         "simple quick small there way get have has list table file string number value values text called named than older old day days week weeks month months year years".split())


def _telling(low: str) -> list[str]:
    return [w for w in re.findall(r"[a-z]{3,}", low) if w not in _NOT_TELLING]


def _score(entry: dict, low: str) -> float:
    """How well a piece fits: every one of its word groups said, then the share of the ask's own telling words it holds.
    0 when a group is missing, or when half of what was asked for is nowhere in the piece."""
    hits = sum(any(word in low for word in group) for group in entry["keys"])
    if hits != len(entry["keys"]):
        return 0
    said = _telling(low)
    held = " ".join([*(w for group in entry["keys"] for w in group), entry["use"], entry["code"]]).lower()
    share = sum(w[:5] in held for w in said) / len(said) if said else 1
    return hits + 2 * share if share >= 0.5 else 0


_WHERE = re.compile(
    r"\b(?:all |the )?(?P<table>[a-z_]+) (?:who are |that are |that is |with |where |whose |having )?(?:an? )?(?P<column>[a-z_]+ )?(?:is |are )?(?P<how>over|under|older than|younger than|above|below|more than|less than|at least|at most|greater than) (?:the age of )?(?P<n>\d+(?:\.\d+)?)")
_SIGN = {"over": ">", "older than": ">", "above": ">", "more than": ">", "greater than": ">", "under": "<", "younger than": "<", "below": "<", "less than": "<", "at least": ">=", "at most": "<="}


def _filtered(ask: Ask) -> str | None:
    """"get all users over 18": the table, column and figure that were said, not an example's."""
    found = _WHERE.search(ask.low)
    if not found or found["table"] in ("all", "is", "are", "get", "with"):
        return None
    people = re.search(r"user|customer|people|employee|student|member|person|patient", found["table"])
    column = (found["column"] or "").strip() or ("age" if people or "er than" in found["how"] else "price")
    return f"```sql\nSELECT *\nFROM {found['table']}\nWHERE {column} {_SIGN[found['how']]} {found['n']};\n```\n\nI took the column to be `{column}`: change it if your table calls it something else, and name the columns you want in place of `*`."


_LATELY = re.compile(r"\b(?P<table>[a-z_]+s)\b(?: (?:made|placed|created|added|from|in|within|over|for))* (?:the )?(?:last|past) (?P<n>\d+ )?(?P<unit>day|week|month|year)s?\b")


def _lately(ask: Ask) -> str | None:
    """"orders from the last 90 days": the table and the span that were said."""
    found = _LATELY.search(ask.low)
    if not found or re.search(r"\b(?:count|total|sum|average|per|each|group)\b", ask.low):
        return None
    n = int(found["n"] or 1)
    column = f"{found['table'].rstrip('s')}_date" if found["table"] in ("orders", "payments", "invoices", "sales") else "created_at"
    return (f"```sql\nSELECT *\nFROM {found['table']}\nWHERE {column} >= CURRENT_DATE - INTERVAL '{n} {found['unit']}{'s' * (n != 1)}'\nORDER BY {column} DESC;\n```\n\n"
            f"I took the date column to be `{column}`. That is PostgreSQL; in MySQL write `INTERVAL {n} {found['unit'].upper()}`, and in SQLite `date('now', '-{n} {found['unit']}s')`.")


def code(ask: Ask) -> str | None:
    """The piece asked for: built from the columns, files or look that were said, a query for the table and figure said, else the
    table's own example."""
    return composer_code_said.code(ask) or (_lately(ask) or _filtered(ask) if language(ask) == "sql" else None) or _stock(ask)


_COUNTED = {"two": 2, "three": 3, "six": 6}


def _as_said(ask: Ask, source: str) -> str:
    """The example's own figure or file ending, put to the one that was said, where the piece holds just one of its kind."""
    span = re.search(r"\b(\d{1,4}|an?|one|two|three|six) (day|week|month|year)s?\b", ask.low)
    if span and len(set(re.findall(r"\b(?:30|7|14|60|90)\b", source))) == 1:
        days = (int(span[1]) if span[1].isdigit() else _COUNTED.get(span[1], 1)) * DAYS_IN[span[2]]
        source = re.sub(r"\b(?:30|7|14|60|90)\b", str(days), source)
    ending = re.search(r"(?<![\w])\.([a-z]{2,4})\b", ask.low)
    if ending and len(endings := set(re.findall(r"\*\.([a-z]{2,4})\b", source))) == 1:
        source = source.replace(f"*.{endings.pop()}", f"*.{ending[1]}")
    return source


def _stock(ask: Ask) -> str | None:
    if not ask.has(_CUE) or ask.has(_OTHER):
        return None
    wanted = language(ask)
    pool = [e for e in tables()["code"] if e["lang"] == (wanted or "python")]
    if wanted == "html" and ask.has(r"\bjavascript\b|\bjs\b"):
        pool = [e for e in tables()["code"] if e["lang"] == "javascript"]
    best = max(pool, key=lambda e: _score(e, ask.low), default=None)
    if not best or not _score(best, ask.low):
        return None
    source = best["code"]
    if said := re.search(r"\bsays? (\w{1,30})", ask.low):
        source = source.replace('"Done"', f'"{said[1].capitalize()}"')
    source = _as_said(ask, source)
    use = best["use"].replace("Done", said[1].capitalize()) if said else best["use"]
    fence = _FENCE.get(best["lang"], best["lang"])
    label = f"{_LABEL[best['lang']]}:\n\n" if best["lang"] in _LABEL else ""
    return f"{label}```{fence}\n{source}\n```\n\n{use}"
