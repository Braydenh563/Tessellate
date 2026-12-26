"""Small, common pieces of code from a table, only when the table holds the task (L-chat-3671)."""

from __future__ import annotations

import re

from tessellate.ai.composer_draft_letters import Ask
from tessellate.ai.composer_draft_verse import tables

_LANGUAGES = (
    ("python", r"\bpython\b|\bpy\b"),
    ("javascript", r"\bjavascript\b|\bjs\b|\bnode\b"),
    ("sql", r"\bsql\b|\bdatabase query\b"),
    ("html", r"\bhtml\b|\bcss\b|\bweb ?page\b|\bdiv\b"),
    ("bash", r"\bbash\b|\bshell\b|\bterminal\b|\bcommand line\b|\bcommand to\b"),
    ("excel", r"\bexcel\b|\bspreadsheet\b|\bgoogle sheets?\b|\bformula\b|\bsumif\b|\bvlookup\b|\bcountif\b"),
    ("regex", r"\bregex\b|\bregexp\b|\bregular expression\b"),
)
#: Languages the table has nothing for: better no answer than the wrong language.
_OTHER = r"\bjava\b|\bc\+\+|\bc#|\brust\b|\bgolang\b|\bruby\b|\bphp\b|\bswift\b|\bkotlin\b|\btypescript\b|\bin c\b"
_CUE = (
    r"\b(?:code|function|script|snippet|program|formula|query|loop|method|command|regex|regexp|regular "
    r"expression|html|css|sql|python|javascript|js|bash|excel|sumif|vlookup|countif|fizz ?buzz|button|div)\b"
)
_FENCE = {"excel": "", "regex": "text", "html": "html"}
_LABEL = {"excel": "Formula", "regex": "Pattern"}


def language(ask: Ask) -> str:
    named = [name for name, pattern in _LANGUAGES if ask.has(pattern)]
    # Regex and SQL are the thing wanted even when the program using them is named too.
    return next((n for n in ("regex", "sql", "excel") if n in named), named[0] if named else "")


def _score(entry: dict, low: str) -> int:
    """How many of the entry's word groups the ask holds; 0 unless it holds all of them."""
    hits = sum(any(word in low for word in group) for group in entry["keys"])
    return hits if hits == len(entry["keys"]) else 0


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


def code(ask: Ask) -> str | None:
    """The piece asked for: a query for the table and figure that were said, else the table's own example."""
    return (_filtered(ask) if language(ask) == "sql" else None) or _stock(ask)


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
    use = best["use"].replace("Done", said[1].capitalize()) if said else best["use"]
    fence = _FENCE.get(best["lang"], best["lang"])
    label = f"{_LABEL[best['lang']]}:\n\n" if best["lang"] in _LABEL else ""
    return f"{label}```{fence}\n{source}\n```\n\n{use}"
