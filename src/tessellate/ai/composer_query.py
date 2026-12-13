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
from dataclasses import dataclass, field
from datetime import date, datetime

from tessellate.ai import composer_records, note_recency, realise
from tessellate.ai.composer_records import Fetch, Query, Source, Where

#: A list answer names at most this many rows; the sentence says how many there were.
SHOWN = 50
_AGG_WORD = {"sum": "total", "avg": "average", "min": "smallest", "max": "largest"}
_ORDER_WORD = {"oldest": "oldest", "newest": "newest"}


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


def _kept(rows: list[dict], q: Query, src: Source) -> list[dict]:
    if q.start and q.end:
        rows = [r for r in rows if (d := _day(r.get(src.when))) and q.start <= d <= q.end]
    if q.only:
        rows = [r for r in rows if r.get(q.only)]
    if q.source == "meeting":
        rows = [r for r in rows if r.get("meeting")]
    return rows


def _joined(rows: list[dict], q: Query, sources: dict[str, Source], fetch: Fetch, today: date) -> list[dict]:
    for name in q.join:
        other = sources[name]
        by_note: dict[object, list[str]] = {}
        for r in other.rows(fetch, today):
            by_note.setdefault(r.get("_note"), []).append(str(r.get(other.label) or ""))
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
    if not src.when:
        return rows
    oldest = q.order == "oldest" or q.pick == "first"
    return sorted(rows, key=lambda r: _day(r.get(src.when)) or date.min, reverse=not oldest)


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


def _cell(row: dict, key: str, src: Source, today: date) -> str:
    value = row.get(key)
    kind = src.columns[key].type if key in src.columns else "list" if isinstance(value, list) else "text"
    if key == src.link and row.get("_link"):
        return str(row["_link"])
    if kind == "date":
        d = _day(value)
        return realise.say_day(d, today, weekday=False) if d else ""
    if kind == "number" and isinstance(value, int | float):
        return _number(value)
    if isinstance(value, list):
        return ", ".join(str(v) for v in value)
    return str(value or "")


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
            word = {"<": "under", ">": "over", "<=": "at most", ">=": "at least", "=": "exactly"}[w.op]
            parts.append(f"with {word} {_number(float(w.value))} {header}".rstrip())  # type: ignore[arg-type]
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


def _lead(q: Query, src: Source, shown: int, total: int) -> str:
    one, many = src.noun
    scope = _scope(q, src)
    if q.limit:
        what = (f"{src.columns[q.sort].header.lower()}, " if q.sort and q.sort in src.columns else "")
        if q.sort and src.columns[q.sort].type == "number":
            most = "most" if q.direction == "desc" else "fewest"
            return f"The {realise.counted(shown, one, many)}{scope} with the {most} {what.rstrip(', ')}:"
        if q.sort:
            return f"The first {realise.counted(shown, one, many)}{scope} by {what.rstrip(', ')}:"
        adjective = "oldest" if q.order == "oldest" else "newest"
        return f"Your {realise.count_word(shown)} {adjective} {many if shown != 1 else one}{scope}:"
    count = realise.counted(total, one, many)
    tail = f", by {src.columns[q.sort].header.lower()}" if q.sort and q.sort in src.columns else (f", {'oldest' if q.order == 'oldest' else 'newest'} first" if src.when else "")
    more = f" (the first {shown} shown)" if shown < total else ""
    return f"{count[0].upper()}{count[1:]}{scope}{more}{tail}:"


def _line(row: dict, cols: tuple[str, ...], src: Source, today: date) -> str:
    label = _cell(row, src.label, src, today) if src.label else ""
    rest = [r for r in (_listed(row, c, src, today) for c in cols if c not in (src.label, src.link)) if r]
    link = f" {row['_link']}" if row.get("_link") and src.link != src.label else ""
    return (f"- {label} ({', '.join(rest)}){link}" if label and rest else f"- {label or ', '.join(rest)}{link}")


def _listed(row: dict, key: str, src: Source, today: date) -> str:
    """A cell inside a list line: a number says its column ("320 words", "1 link")."""
    said = _cell(row, key, src, today)
    if said and key in src.columns and src.columns[key].type == "number":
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
    detail = ", ".join(x for x in (_cell(row, c, src, today) for c in cols) if x)
    label = _cell(row, src.label, src, today) if src.label else ""
    return f"Your {q.pick} {src.noun[0]}{_scope(q, src)}: {label}{f' ({detail})' if detail else ''}."


def _general(q: Query) -> bool:
    """Whether the query uses a clause only the engine answers (the kind's own words answer the rest)."""
    return bool(q.limit or q.offset or q.sort or q.group or q.agg or q.where or q.join)


def run(q: Query, sources: dict[str, Source], fetch: Fetch, today: date) -> Result:
    src = sources[q.table]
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
        said = _number(res.value) if res.value is not None else "nothing"
        res.sentence = res.text = f"The {_AGG_WORD[q.agg]} {src.columns[measure].header.lower()} of {realise.counted(len(rows), one, many)}{_scope(q, src)} is {said}."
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


def answer(question: str, today: date, sources: list[Source], fetch: Fetch, *, asked: bool = False) -> Result | None:
    """The question's answer when it is a query over a known source and asks what only a query answers. `asked`:
    the model called for a records query (`query_records`), so a counted recency list is the reader's too."""
    q = composer_records.parse(question, today, sources)
    if q is None:
        return None
    by_name = {s.name: s for s in sources}
    src = by_name[q.table]
    if not (q.exacting or (src.say and (q.structured or q.count))) or _left_to_others(question, q, src, asked=asked):
        return None
    return run(q, by_name, fetch, today)


#: Words that may stand before a source's noun and are the query's own ("my 2 latest notes", "every note").
_BEFORE_NOUN = frozenset("""my the all every each your any which what how many latest newest oldest earliest first last recent most
least few some these those of 's""".split()) | frozenset(composer_records._NUMBER_WORDS)
#: "which notes have a table": the kind of note, not the answer's shape.
_KIND_TABLE = re.compile(r"\b(?:have|has|with|contains?|containing)\s+(?:a\s+)?(?:table|spreadsheet|grid)s?\b", re.I)


def _left_to_others(question: str, q: Query, src: Source, *, asked: bool = False) -> bool:
    """A notes ask the reader would answer short of what it says, left to the composer's own readers, which
    read all of it (hub regressions 2026-12-13): a word before "notes" it cannot place ("my 2 latest baking
    notes", "sum up my biology notes"), a subject or a tag, category or word filter with nothing a query adds
    ("notes tagged baking", "how many notes are tagged work", "notes mentioning Lisbon"), a bare "notes" and
    nothing else ("what does mulch mean in my notes": a measure needs a group to be one), or a table that is a
    kind of note."""
    if src.name != "notes":
        return False
    if _unplaced(question, src) or _KIND_TABLE.search(question):
        return True
    laid_out = bool(q.group or q.join or q.shape == "table" or q.columns)
    recent = None if asked else note_recency.recency(question)
    if recent is not None and recent.said_count and not laid_out:
        return True  # "my 3 oldest notes", "my 2 newest notes about baking": the recency reader's counted list
    return not (q.limit or q.offset or q.sort or laid_out) and _nothing_added(q)


def _nothing_added(q: Query) -> bool:
    """An ask with nothing a query adds: a subject, a tag, category or word filter, or a bare "notes"."""
    plain_filter = bool(q.where) and all(w.op in ("=", "like", "starts", "ends") and w.column in ("", "tags", "category") for w in q.where)
    return plain_filter or bool(q.subject) or not (q.where or q.order or q.pick or q.count or q.period or q.only or q.source)


def _unplaced(question: str, src: Source) -> bool:
    """A word before the source's noun the reader cannot place: "baking" in "my 2 latest baking notes"."""
    words = re.findall(r"[a-z0-9']+", question.lower())
    return any(not (words[i - 1].isdigit() or words[i - 1] in _BEFORE_NOUN) for i, w in enumerate(words) if i and w in src.noun)
