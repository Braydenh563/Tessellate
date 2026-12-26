"""The query engine (L-chat-631): one `composer_records.Query` over one `Source`, answered as rows.

`run(query, sources, fetch, today)` filters (period, flags, subject by words and by meaning, where),
joins, sorts, offsets, limits, groups and aggregates the source's rows and returns a `Result`: the
rows as values, the columns with their headers and types, the total before the limit, the aggregate,
the groups, a short sentence and the whole answer as markdown (`text`). `published(result)` is the
same as plain JSON for the chat event (`"result"` on the answer event), the shape the layouts read
(L-chat-633):

    {"table": "notes", "noun": ["note", "notes"], "sentence": "The 12 newest notes, newest first:",
     "columns": [{"key": "date", "header": "Date", "type": "date"}, ...],
     "rows": [{"date": "2026-12-13", "title": "Postgres", "_note": 12, "_link": "[**Postgres**](#/notes/12)"}],
     "total": 40, "value": null, "agg": "", "group": "", "groups": [{"key": "December 2026", "count": 4, "value": null}]}
"""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from datetime import date, datetime

from tessellate.ai import clock_words, composer_records, toolwords, note_recency, realise
from tessellate.ai.composer_records import Fetch, Query, Source, Where

#: A list answer names at most this many rows; the sentence says how many there were.
SHOWN = 50
_AGG_WORD = {"sum": "total", "avg": "average", "min": "smallest", "max": "largest"}


@dataclass
class Result:
    table: str
    noun: tuple[str, str]
    columns: tuple[str, ...] = ()
    headers: tuple[str, ...] = ()
    types: tuple[str, ...] = ()
    rows: list[dict] = field(default_factory=list)
    total: int = 0
    value: float | None = None
    agg: str = ""
    group: str = ""
    groups: list[dict] = field(default_factory=list)
    sentence: str = ""
    text: str = ""


def _day(value: object) -> date | None:
    if isinstance(value, datetime):
        return value.date()
    return value if isinstance(value, date) else None


def _words(text: str) -> list[str]:
    return [w for w in re.findall(r"[a-z0-9]+", text.lower()) if len(w) > 2 and w not in {"the", "and", "for", "with", "about", "my", "our"}]


def _haystack(row: dict, src: Source) -> str:
    cols = src.text or tuple(k for k, c in src.columns.items() if c.type in ("text", "word", "list"))
    return " ".join(" ".join(v) if isinstance(v, list) else str(v or "") for v in (row.get(c) for c in cols)).lower()


def _has(hay: str, word: str) -> bool:
    stem = word[:-1] if word.endswith("s") and len(word) > 3 else word
    return re.search(rf"\b{re.escape(stem)}", hay) is not None


def _about(rows: list[dict], q: Query, src: Source, fetch: Fetch) -> list[dict]:
    """Rows about the subject: every word in a text column, or the note near it by meaning."""
    words = _words(q.subject)
    if not words:
        return rows
    near = set(fetch.meaning(q.subject) or []) if q.meaning else set()
    return [r for r in rows if all(_has(_haystack(r, src), w) for w in words) or (r.get("_note") in near)]


def _cell_matches(value: object, w: Where) -> bool:  # noqa: PLR0911
    if isinstance(value, list):
        return any(_cell_matches(v, w) for v in value)
    if w.op in ("<", ">", "<=", ">=") or isinstance(w.value, float | int):
        try:
            a, b = float(value), float(w.value)  # type: ignore[arg-type]
        except (TypeError, ValueError):
            return False
        return {"<": a < b, ">": a > b, "<=": a <= b, ">=": a >= b, "=": a == b, "!=": a != b}[w.op]
    said, want = str(value or "").lower(), str(w.value).lower()
    if w.op == "starts":
        return said.startswith(want)
    if w.op == "ends":
        return said.endswith(want)
    if w.op == "like":
        return want in said
    return (said == want) != (w.op == "!=")


def _where(rows: list[dict], q: Query, src: Source) -> list[dict]:
    for w in q.where:
        if w.column:
            rows = [r for r in rows if _cell_matches(r.get(w.column), w)]
        else:
            rows = [r for r in rows if _cell_matches(_haystack(r, src), Where("", w.op if w.op == "like" else w.op, w.value))
                    or (w.op != "like" and any(_cell_matches(r.get(c), w) for c in src.text))]
    return rows


def _when(q: Query, src: Source) -> str:
    """The date column a period and an order read: "which boards did I edit between 8 and 14 November" is the edited
    date, not the made one."""
    return "edited" if src.when and "edited" in src.columns and toolwords.doing(q.text) == "edited" else src.when


def _kept(rows: list[dict], q: Query, src: Source) -> list[dict]:
    if q.start and q.end:
        when = _when(q, src)
        rows = [r for r in rows if (d := _day(r.get(when))) and q.start <= d <= q.end]
    if q.only:
        rows = [r for r in rows if r.get(q.only)]
    if q.source == "meeting":
        rows = [r for r in rows if r.get("meeting")]
    return rows


def _joined(rows: list[dict], q: Query, sources: dict[str, Source], fetch: Fetch, today: date) -> list[dict]:
    for name in q.join:
        other = sources[name]
        by_note: dict[object, list[str]] = {}
        for r in other.rows(fetch, today):  # a row with `_ends` (a link) joins to both its notes, naming the other one
            for note, said in (r.get("_ends") or {r.get("_note"): r.get(other.label)}).items():
                by_note.setdefault(note, []).append(str(said or ""))
        rows = [{**r, name: by_note.get(r.get("_note"), [])} for r in rows]
    return rows


def _sort_key(col: str) -> Callable[[dict], tuple]:
    def key(row: dict) -> tuple:
        value = row.get(col)
        if isinstance(value, list):
            value = len(value)
        if isinstance(value, datetime):
            value = value.date()
        return (value is None, value if value is not None else 0) if not isinstance(value, str) else (False, value.lower())
    return key


def _sorted(rows: list[dict], q: Query, src: Source) -> list[dict]:
    if q.sort:
        present = [r for r in rows if r.get(q.sort) is not None]
        return sorted(present, key=_sort_key(q.sort), reverse=q.direction == "desc") + [r for r in rows if r.get(q.sort) is None]
    if src.rank and not q.order and not q.pick:
        return sorted(rows, key=lambda r: (-(r.get(src.rank) or 0), str(r.get(src.label) or "").lower()))
    if not src.when:
        return rows
    oldest = q.order == "oldest" or q.pick == "first"
    when = _when(q, src)
    return sorted(rows, key=lambda r: _day(r.get(when)) or date.min, reverse=not oldest)


def _group_key(row: dict, group: str, src: Source) -> list[str]:
    if group in ("month", "year", "day", "week"):
        d = _day(row.get(src.when))
        if d is None:
            return []
        return [{"month": f"{d:%B %Y}", "year": str(d.year), "day": realise.say_day(d, weekday=False) + f" {d.year}",
                 "week": f"Week of {realise.say_day(d.fromordinal(d.toordinal() - d.weekday()), weekday=False)}"}[group]]
    value = row.get(group)
    return [str(v) for v in value] if isinstance(value, list) else [str(value)] if value not in (None, "") else []


def _measure(q: Query, src: Source) -> str:
    named = [c for c in q.columns if src.columns.get(c) and src.columns[c].type == "number"]
    return named[0] if named else src.measure


def _aggregate(rows: list[dict], agg: str, col: str) -> float | None:
    values = [float(r[col]) for r in rows if isinstance(r.get(col), int | float)]
    if not values:
        return None
    return {"sum": sum, "avg": lambda v: sum(v) / len(v), "min": min, "max": max}[agg](values)


def _grouped(rows: list[dict], q: Query, src: Source) -> list[dict]:
    keyed: dict[str, list[dict]] = {}
    for r in rows:
        for k in _group_key(r, q.group, src):
            keyed.setdefault(k, []).append(r)
    measure = _measure(q, src)
    out = [{"key": k, "count": len(v), "value": _aggregate(v, q.agg, measure) if q.agg and measure else None} for k, v in keyed.items()]
    if q.group in ("month", "year", "day", "week"):
        firsts = {k: min(_day(r.get(src.when)) or date.min for r in v) for k, v in keyed.items()}
        return sorted(out, key=lambda g: firsts[g["key"]], reverse=q.order != "oldest")
    return sorted(out, key=lambda g: (-g["count"], g["key"].lower()))


def _number(v: float) -> str:
    return f"{int(v):,}" if float(v).is_integer() else f"{v:,.2f}".rstrip("0").rstrip(".")


def _said_time(value: datetime, today: date) -> str:
    """A time column (a reminder's due) says its day and clock: "today at 4pm", "Friday 18 December at 9am"."""
    gap = (value.date() - today).days
    day = {0: "today", 1: "tomorrow", -1: "yesterday"}.get(gap) or realise.say_day(value.date(), today)
    return f"{day} at {clock_words.clock_time(value)}"


def _cell(row: dict, key: str, src: Source, today: date) -> str:
    value = row.get(key)
    kind = src.columns[key].type if key in src.columns else "list" if isinstance(value, list) else "text"
    if key == src.link and row.get("_link"):
        return str(row["_link"])
    if kind == "time" and isinstance(value, datetime):
        return _said_time(value, today)
    if kind == "date":
        d = _day(value)
        return realise.say_day(d, today, weekday=False) if d else ""
    if kind == "number" and isinstance(value, int | float):
        return str(row.get("_unit") or "") + _number(value)
    if isinstance(value, list):
        return ", ".join(str(v) for v in value)
    return str(value or "")


def _compared(w: Where, src: Source, header: str) -> str:
    """ "over 10 km", "over 300 words", "with over 1 item": a filter on a number, said once."""
    word = {"<": "under", ">": "over", "<=": "at most", ">=": "at least", "=": "exactly"}[w.op]
    said = _number(float(w.value))  # type: ignore[arg-type]
    unit = src.columns[w.column].unit if w.column in src.columns else ""
    if said == "1" and header.endswith("s"):
        header = header[:-1]
    return f"{word} {said} {unit}" if unit else f"{word} {said}" if header in src.noun else f"with {word} {said} {header}".rstrip()


def _scope(q: Query, src: Source) -> str:
    parts = [f"about {q.subject}" if q.subject else ""]
    for w in q.where:
        header = src.columns[w.column].header.lower() if w.column in src.columns else ""
        if w.column == "tags":
            parts.append(f"tagged {w.value}")
        elif w.column == "category":
            parts.append(f"in {w.value}")
        elif w.op in ("like", "starts", "ends"):
            parts.append({"like": "containing", "starts": "starting with", "ends": "ending with"}[w.op] + f" “{w.value}”")
        elif w.op in ("<", ">", "<=", ">=", "="):
            parts.append(_compared(w, src, header))
    parts += ["from meetings" if q.source else "", q.period]
    return "".join(f" {p}" for p in parts if p)


def _shown_columns(q: Query, src: Source) -> tuple[str, ...]:
    named = tuple(c for c in q.columns if c in src.columns or c in q.join)
    cols = named or (src.default or tuple(src.columns))
    extra = tuple(j for j in q.join if j not in cols)
    sort = (q.sort,) if q.sort and q.sort not in cols and q.sort in src.columns else ()
    return cols + extra + sort


def _header(key: str, src: Source, sources: dict[str, Source]) -> str:
    if key in src.columns:
        return src.columns[key].header
    return sources[key].noun[1].capitalize() if key in sources else key.capitalize()


def _lead_limited(q: Query, src: Source, shown: int, scope: str) -> str:
    """The lead of "the top three ...", "my last five ...": the sort said, or the order."""
    one, many = src.noun
    what = src.columns[q.sort].header.lower() if q.sort and q.sort in src.columns else ""
    if q.sort and src.columns[q.sort].type == "number":
        if what in (one, many):  # "the three largest amounts", not "with the most amount"
            return f"The {realise.count_word(shown)} {'largest' if q.direction == 'desc' else 'smallest'} {many if shown != 1 else one}{scope}:"
        return f"The {realise.counted(shown, one, many)}{scope} with the {'most' if q.direction == 'desc' else 'fewest'} {what}:"
    if q.sort:
        return f"The first {realise.counted(shown, one, many)}{scope} by {what}:"
    adjective = "oldest" if q.order == "oldest" else "newest"
    if q.offset:
        return f"{many.capitalize()} {q.offset + 1} to {q.offset + shown}{scope}, {adjective} first:"
    return f"Your {realise.count_word(shown)} {adjective} {many if shown != 1 else one}{scope}:"


def _lead(q: Query, src: Source, shown: int, total: int) -> str:
    one, many = src.noun
    scope = _scope(q, src)
    if q.limit:
        return _lead_limited(q, src, shown, scope)
    count = realise.counted(total, one, many)
    tail = _tail(q, src)
    more = f" (the first {shown} shown)" if shown < total else ""
    if _tag_listing(q) and not more:  # the tag listing's own words, model or none (tests/test_composer_five_1031.py)
        return f"Here are your {realise.counted(total, one, many)} tagged #{q.where[0].value}{tail}:"
    return f"{count[0].upper()}{count[1:]}{scope}{more}{tail}:"


def _tag_listing(q: Query) -> bool:
    return q.table == "notes" and len(q.where) == 1 and q.where[0].column == "tags" and not (q.subject or q.order or q.sort or q.shape == "table" or q.join)


def _tail(q: Query, src: Source) -> str:
    if q.sort and q.sort in src.columns:
        return f", by {src.columns[q.sort].header.lower()}"
    if src.rank and not q.order:
        return f", most {src.columns[src.rank].header.lower()} first"
    return f", {'oldest' if q.order == 'oldest' else 'newest'} first" if src.when else ""


def _line(row: dict, cols: tuple[str, ...], src: Source, today: date) -> str:
    label = _cell(row, src.label, src, today) if src.label else ""
    rest = [r for r in (_listed(row, c, src, today) for c in cols if c not in (src.label, src.link)) if r]
    link = f" {row['_link']}" if row.get("_link") and src.link != src.label else ""
    return (f"- {label} ({', '.join(rest)}){link}" if label and rest else f"- {label or ', '.join(rest)}{link}")


def _listed(row: dict, key: str, src: Source, today: date) -> str:
    """A cell inside a list line: a number says its column ("320 words", "1 link")."""
    said = _cell(row, key, src, today)
    if isinstance(row.get(key), list) and key in src.columns and src.columns[key].type == "number":
        return f"{src.columns[key].header.lower()}: {said}" if said else ""  # a join that took a count's name
    if said and key in src.columns and src.columns[key].type == "number" and not row.get("_unit"):
        header = src.columns[key].header.lower()
        return f"{said} {header[:-1] if said == '1' and header.endswith('s') else header}"
    return said


def _said_rows(res: Result, q: Query, src: Source, today: date) -> str:
    rows = res.rows
    cells = [{k: _cell(r, k, src, today) for k in res.columns} for r in rows]
    if q.shape == "table":
        body = realise.table(cells, dict(zip(res.columns, res.headers, strict=True)))
    else:
        body = "\n".join(_line(r, res.columns, src, today) for r in rows)
    return f"{res.sentence}\n\n{body}"


def _said_groups(res: Result, q: Query, src: Source) -> str:
    head = "Month" if q.group == "month" else q.group.capitalize() if q.group in ("year", "day", "week") else src.columns[q.group].header
    value = f"{_AGG_WORD[q.agg].capitalize()} {src.columns[_measure(q, src)].header.lower()}" if q.agg and _measure(q, src) else ""
    rows = [{"key": g["key"], "count": str(g["count"]), **({"value": _number(g["value"]) if g["value"] is not None else ""} if value else {})} for g in res.groups]
    headers = {"key": head, "count": src.noun[1].capitalize(), "value": value}
    return f"{res.sentence}\n\n{realise.table(rows, headers)}"


def _picked(rows: list[dict], q: Query, src: Source, today: date) -> str:
    row = rows[0]
    cols = tuple(c for c in _shown_columns(q, src) if c != src.label)
    detail = ", ".join(x for x in (_listed(row, c, src, today) for c in cols) if x)
    label = _cell(row, src.label, src, today) if src.label else ""
    if q.pick in ("most", "fewest"):  # "which board has the most items"
        return f"Your {src.noun[0]} with the {q.pick} {src.columns[q.sort].header.lower()}: {label}{f' ({detail})' if detail else ''}."
    return f"Your {q.pick} {src.noun[0]}{_scope(q, src)}: {label}{f' ({detail})' if detail else ''}."


def _general(q: Query) -> bool:
    """Whether the query uses a clause only the engine answers (the kind's own words answer the rest)."""
    return bool(q.limit or q.offset or q.sort or q.group or q.agg or q.where or q.join)


def run(q: Query, sources: dict[str, Source], fetch: Fetch, today: date) -> Result:
    src = sources[q.table]
    if q.only in src.flag_nouns:
        src = replace(src, noun=src.flag_nouns[q.only])
    res = Result(table=src.name, noun=src.noun, agg=q.agg, group=q.group)
    if src.say and not _general(q):
        res.text = src.say(q, fetch, today) or ""
        res.sentence = res.text.split("\n", 1)[0]
        return res
    rows = _kept(src.rows(fetch, today), q, src)
    rows = _where(_about(rows, q, src, fetch), q, src)
    rows = _sorted(_joined(rows, q, sources, fetch, today), q, src)
    res.total = len(rows)
    return _answer(res, rows, q, src, sources, today)


def _answer(res: Result, rows: list[dict], q: Query, src: Source, sources: dict[str, Source], today: date) -> Result:
    one, many = src.noun
    if not rows:
        res.sentence = res.text = f"I found no {many}{_scope(q, src)}."
        return res
    if q.group:
        res.groups = _grouped(rows, q, src)
        res.sentence = f"{many.capitalize()}{_scope(q, src)} by {q.group if q.group in ('month', 'year', 'day', 'week') else src.columns[q.group].header.lower()}:"
        res.text = _said_groups(res, q, src)
        return res
    if q.agg and (measure := _measure(q, src)):
        res.value = _aggregate(rows, q.agg, measure)
        res.sentence = res.text = _aggregated(res.value, q, src, measure, len(rows), str(rows[0].get("_unit") or ""))
        return res
    if q.count:
        n = realise.counted(len(rows), one, many)
        res.sentence = res.text = f"{n[0].upper()}{n[1:]}{_scope(q, src)}."
        return res
    if q.pick:
        res.rows = [rows[0]]
        res.sentence = res.text = _picked(rows, q, src, today)
        return res
    shown = rows[q.offset:][: q.limit or SHOWN]
    res.rows, res.columns = shown, _shown_columns(q, src)
    res.headers = tuple(_header(k, src, sources) for k in res.columns)
    res.types = tuple(src.columns[k].type if k in src.columns else "list" for k in res.columns)
    res.sentence = _lead(q, src, len(shown), res.total)
    res.text = _said_rows(res, q, src, today)
    return res


def _aggregated(value: float | None, q: Query, src: Source, measure: str, n: int, unit: str = "") -> str:
    """ "Three notes tagged books, with 11.7 words on average."; the extreme says its record's own value.
    A unit is said before the figure, which then needs no header ("with $2,270 in total", L-chat-628)."""
    counted = realise.counted(n, *src.noun)
    said = unit + _number(round(value, 1)) if value is not None else "no"
    how = {"sum": "in total", "avg": "on average", "min": "at the least", "max": "at the most"}[q.agg]
    header = "" if unit and value is not None else f" {src.columns[measure].header.lower()}"
    return f"{counted[0].upper()}{counted[1:]}{_scope(q, src)}, with {said}{header} {how}."


def _plain(value: object) -> object:
    if isinstance(value, datetime | date):
        return value.isoformat()
    return value


def published(res: Result) -> dict:
    """The result as plain JSON: what the chat event carries for the layouts (L-chat-633)."""
    return {
        "table": res.table, "noun": list(res.noun), "sentence": res.sentence, "total": res.total, "value": res.value, "agg": res.agg,
        "group": res.group, "groups": res.groups,
        "columns": [{"key": k, "header": h, "type": t} for k, h, t in zip(res.columns, res.headers, res.types, strict=True)],
        "rows": [{k: _plain(r.get(k)) for k in (*res.columns, "_note", "_link")} for r in res.rows],
    }


def answer(question: str, today: date, sources: list[Source], fetch: Fetch, *, ask: bool = False, model_up: bool = False) -> Result | None:
    """The question's answer when it is a query over a known source and asks what only a query answers. `ask`: the
    Ask surface, whose composer readers answer a plain notes ask; Chat's is the reader's rows (L-chat-631)."""
    q = composer_records.parse(question, today, sources)
    if q is None:
        return None
    by_name = {s.name: s for s in sources}
    src = by_name[q.table]
    if not (q.exacting or ((src.say or src.plain) and (q.structured or q.count or q.subject or q.listed))) or (src.leaves and src.leaves(q)) or _left_to_others(question, q, src, ask=ask, model_up=model_up):
        return None
    res = run(q, by_name, fetch, today)
    return res if res.text else None  # a kind's own reader may decline a plain question it cannot settle


#: Words that may stand before a source's noun and are the query's own ("my 2 latest notes", "every note").
_BEFORE_NOUN = frozenset("""my the all every each your any which what how many latest newest oldest earliest first last recent most
least few some these those of 's""".split()) | frozenset(composer_records._NUMBER_WORDS)
#: "which notes have a table": the kind of note, not the answer's shape.
_KIND_TABLE = re.compile(r"\b(?:have|has|with|contains?|containing)\s+(?:a\s+)?(?:table|spreadsheet|grid|checklist|check list)s?\b", re.I)


#: "What do my notes mentioning Lisbon say": what the notes say, which the composer reads; the reader lists rows.
#: "What do my notes containing test have in them" asks what they say, as "... say" does (1487).
_SAYS = re.compile(r"\bwhat (?:do|does|did)\b.*\b(?:say|says|said|ha(?:ve|s) in (?:them|it))\W*$", re.I)
#: "How many notes in each category": the statistics' one-line count; "count my notes by category" is the table.
_EACH = re.compile(r"\b(?:in|for) each\b", re.I)
#: "Notes by tag recipes": a value after the grouping, which the reader would drop and group the whole notebook.
_VALUED_GROUP = re.compile(r"\bby (?:tags?|categor(?:y|ies)|folders?)\s+#?(?!(?:and|as|with|in|from|then|sorted|oldest|newest|for|of|over)\b)[\w-]+", re.I)
#: "Chart my notes by category": the chart reader draws it and says what it shows (`chat_said._chart_line`).
_CHARTED = re.compile(r"\b(?:chart|graph|plot|visuali[sz]e)\b", re.I)
#: "What's on my revision board": one board's cards, the board reader's, never the board listed (class F, 1357).
_ON_ONE = re.compile(r"\bwhat(?:'s|’s|s| is)? (?:on|in) (?:my|the|this) .*\b(?:board|map)\W*$", re.I)


def _left_to_others(question: str, q: Query, src: Source, *, ask: bool, model_up: bool = False) -> bool:
    """A notes ask the reader would answer short of what it says, left to the composer's own readers. On either
    surface: what notes say, a count in each category or tag, a grouping with a value after it, and a chart. On Ask, whose composer readers answer a
    plain notes ask (Chat's is the reader's rows, tests/test_composer_records_l631.py; hub 2026-12-13): a word
    before "notes" it cannot place ("my 2 latest baking notes", "sum up my biology notes"), a subject or a tag,
    category or word filter with nothing a query adds ("notes tagged baking", "how many notes are tagged work",
    "notes mentioning Lisbon"), a bare "notes" and nothing else ("what does mulch mean in my notes": a measure needs a group to be one), or a table that is a
    kind of note."""
    if src.name == "boards":
        return bool(_SAYS.search(question) or _ON_ONE.search(question))
    if src.name != "notes":
        return False
    if _SAYS.search(question) or _KIND_TABLE.search(question) or (_counted_by_group(q) and _EACH.search(question)):
        return True
    if (q.group and _VALUED_GROUP.search(question)) or (q.group and _CHARTED.search(question)) or _bare_table(q):
        return True
    if names_one_note(question, q.agg == "sum" or re.search(r"\btotal\b", question, re.I) is not None):
        return True
    return ask and _left_on_ask(question, q, src, model_up=model_up)


#: "From my shop prices note, what do the bicycle and the helmet cost": one note, named by what it is called, which is searched for;
#: a money note elsewhere is not the answer (L-chat-1540). One singular "note" after the words a reader places does not count.
_NAMED_NOTE = re.compile(r"\b(?:from|in|per|using|according to|check|read|see)\s+(?:my|the|this|that)\s+((?:[\w'&-]+\s+){1,4})notes?\b", re.I)

#: "The total of my paint costs note" is that note's figures added, never the notes of the notebook counted.
_SUMMED_NOTE = re.compile(r"\b(?:my|the|this|that)\s+((?:[\w'&-]+\s+){1,4})note\b", re.I)


def names_one_note(question: str, summed: bool = False) -> bool:
    named = [*_NAMED_NOTE.finditer(question), *(_SUMMED_NOTE.finditer(question) if summed else ())]
    return any(not (w.isdigit() or w.lower() in _BEFORE_NOUN) for found in named for w in found.group(1).split())


def _left_on_ask(question: str, q: Query, src: Source, *, model_up: bool = False) -> bool:
    if _unplaced(question, src) or _counted_by_group(q):
        return True
    laid_out = bool(q.group or q.join or q.shape == "table" or q.columns)
    #: With a model up a counted recency list is the reader's too: the rows and cards the model's `read_records` reads (L-chat-634).
    if not laid_out and not model_up and _counted_recency(question):
        return True
    return not (q.limit or q.offset or q.sort or laid_out) and _nothing_added(q)


def _counted_recency(question: str) -> bool:
    """"My 3 oldest notes", "my 2 newest notes about baking": the recency reader's counted list."""
    recent = note_recency.recency(question)
    return recent is not None and recent.said_count


def _counted_by_group(q: Query) -> bool:
    """"How many notes in each category": the statistics' own one-line counted list (tests/test_model_writes_facts_1027.py)."""
    return q.count and q.group in ("category", "tags") and not (q.where or q.subject or q.join or q.shape == "table" or q.columns or q.limit or q.period)


def _bare_table(q: Query) -> bool:
    """"Show my notes as a table": the newest notes drawn as a table (`tool_say._list_notes_table`, L-chat-253), never
    every note in the notebook; a column, filter, order or count asked for is the reader's ("the last 3 notes as a table")."""
    added = (q.columns, q.where, q.subject, q.limit, q.offset, q.sort, q.order, q.group, q.join, q.period, q.start, q.end,
             q.count, q.only, q.pick, q.agg, q.meaning, q.source)
    return q.shape == "table" and not any(added)


def _nothing_added(q: Query) -> bool:
    """An ask with nothing a query adds: a subject, a tag, category or word filter, or a bare "notes"."""
    plain_filter = bool(q.where) and all(w.op in ("=", "like", "starts", "ends") and w.column in ("", "tags", "category") for w in q.where)
    return plain_filter or bool(q.subject) or not (q.where or q.order or q.pick or q.count or q.period or q.only or q.source)


def _unplaced(question: str, src: Source) -> bool:
    """A word before the source's noun the reader cannot place: "baking" in "my 2 latest baking notes"."""
    words = re.findall(r"[a-z0-9']+", question.lower())
    return any(not (words[i - 1].isdigit() or words[i - 1] in _BEFORE_NOUN) for i, w in enumerate(words) if i and w in src.noun)
