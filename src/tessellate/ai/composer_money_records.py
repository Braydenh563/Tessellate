"""Money in the notes as records (LEDGER L-chat-628): every amount read once
into a row (month, category, amount, currency, kind, note), so a question in
any wording is a query over rows, not a search for a sentence. The owner,
2026-12-13: "It needs to be like an sql database where I can ask for details
in whatever wording and exact specifications".

Two shapes are read. A sentence with a priced amount ("Rent is $1,800 a
month", "Paid $45 for groceries", "Rent goes up to $1,950 in January"): its
category is the words before the figure, else the thing after "for" or "on".
And, in a money note (a currency sign, or filed or titled budget, money,
spending, expenses, bills), a "Label number" clause ("Rent 1800. Groceries
420."), whose month is the one the note's title names, else the month it was
written. A spent list with no sign ("Spent 6.50 on coffee, 14 on lunch and 62
on petrol", L-chat-937) is a row a clause. Saving goals, debts and refunds
are not spending and are left out.

Dates and figures are read by the recogniser (`tests/test_one_reader.py`).
Nothing here writes; the model and the composer read the same rows
(CHAT_PLAN decision 75).
"""

from __future__ import annotations

import re
from collections import Counter
from datetime import date, datetime
from typing import NamedTuple

from tessellate.ai import recognise
from tessellate.ai.composer_records import Column, Fetch, Query, Source
from tessellate.core import first_line, text_memo

#: A note about money even with no currency sign: its title, category or tags say so.
_MONEY_NOTE = re.compile(r"\b(?:budgets?|money|spending|spend|expenses?|bills?|costs?|finances?|outgoings)\b", re.I)
#: "Rent 1800", "- Groceries: $140.50", "Eating out 90": a label and a bare figure, the whole clause.
_LABELLED = re.compile(r"^\s*(?:[-*]\s*)?(?P<label>[A-Za-z][A-Za-z'&/ -]{0,30}?)\s*[:=]?\s*[$£€¥]?\s*(?P<n>\d[\d,]*(?:\.\d+)?)\s*$")
#: Not spending: a goal to save, money owed or lent, a refund, income.
_NOT_SPENDING = re.compile(r"\b(?:save|saving|savings|goals?|targets?|owe[sd]?|lent|lend|borrow\w*|refund\w*|earn\w*|salary|income|paid me|paid back)\b", re.I)
#: A figure that moves: "goes up to", "rises to", "now".
_CHANGE = re.compile(r"\b(?:goes|went|going|will go|is going|gone|rises?|rose|risen|increases?d?|drops?|dropped|falls?|fell|decreases?d?|up to|down to|now)\b", re.I)
_RATE = re.compile(r"\b(?:a|per|each|every)\s+month\b|\bmonthly\b", re.I)
#: Words before a figure that are verbs and fillers, not what it was for.
_FILLER = frozenset("i we my our the a an is are was were be been paid pay spent spend bought cost costs costing goes went going will go up down to rises rose increased decreased now about around roughly approximately came come comes total of at on for in and it this that".split())
_SPLIT = re.compile(r"(?<!\d)[.;!?\n](?!\d)|(?<=\d)\.(?=\s|$)")
#: The parts of a list: the comma inside "$31,200" ends none ("Spent $31" was read out of it).
_CLAUSES = re.compile(r",(?!\d{3}(?!\d))|;|\band\b")
_CLAUSE_END = re.compile(r"(?:[,;]|\band)\s*$", re.I)
_AFTER = re.compile(r"^\s*(?:for|on)\s+(?:the\s+|my\s+|some\s+)?(?P<what>[A-Za-z][A-Za-z' -]{0,30}?)(?=\s+(?:in|on|at|with|by|to|for|from|because|so)\b|[,.;]|$)", re.I)


#: "Spent 6.50 on coffee", "14 on lunch", "paid 30 for the tickets": one clause of a spent list, the figure right before "on" or "for"
#: (so "3 hours on the deck" is not one).
_SPENT_CLAUSE = re.compile(
    r"^\s*(?:[-*]\s*)?(?:(?:i|we)\s+)?(?:(?:also|then|just)\s+)?(?P<verb>spent|paid|spend|pay)?\s*(?:(?:about|around|roughly)\s+)?"
    r"(?P<sign>[$£€¥])?\s*(?P<n>\d[\d,]*(?:\.\d+)?)\s+(?:on|for)\s+(?:(?:the|my|some|a|an)\s+)?(?P<what>[A-Za-z][A-Za-z' -]{0,30}?)"
    r"\s*(?=\s(?:in|on|at|with|by|to|from|because|so)\b|$)", re.I)
_SPEND_VERB = re.compile(r"\b(?:spent|paid|spend|pay)\b", re.I)


class Amount(NamedTuple):
    """One amount the notes hold: the month it is for (the first of it), what
    it was for, the figure, its sign, how it was said and where."""

    month: date
    category: str
    amount: float
    currency: str
    kind: str  # "spent", "budget", "rate" or "change"
    note_id: int | None
    note: str
    text: str
    #: Read off a "Label number" line, not a priced sentence: the older reader (`composer_money`) reads only sentences.
    line: bool = False


def title_of(note: dict) -> str:
    """The note's name as the composer says it: its title, else its first line without a heading mark."""
    first = str(note.get("title") or first_line.of(note.get("content")))
    return first.lstrip("# ").strip()


def _written(note: dict) -> date:
    made = note.get("created_at")
    if isinstance(made, datetime):
        return made.date()
    if isinstance(made, date):
        return made
    return datetime.fromisoformat(str(made)).date()


def _title_month(title: str, written: date) -> date | None:
    """The month a note's title names ("Budget October"), in the year it was
    written, or the year before when that month is still ahead ("December" written on 2 January)."""
    named = [w for w in re.findall(r"[a-z]+", title.lower()) if w in recognise.MONTH_NAMES]
    if not named:
        return None
    month = recognise._MONTHS[named[0]]  # noqa: SLF001
    return date(written.year - (1 if month > written.month + 1 else 0), month, 1)


def _said_month(sentence: str, written: date) -> date | None:
    """The month a sentence names ("in January"), read by the recogniser: the
    first such month from the one written onward, else the latest before."""
    #: The recogniser costs most of a budget turn (L-general-2205: 0.87 s of 1.49 s at 1,200 notes), and a month
    #: range needs a month's name or the word "month" ("last month"): a sentence with neither skips it.
    lowered = sentence.lower()
    if "month" not in lowered and not any(w in recognise.MONTH_NAMES for w in re.findall(r"[a-z]+", lowered)):
        return None
    starts = [span.value[0] for span in recognise.recognise(sentence, now=datetime.combine(written, datetime.min.time()))
              if span.kind == "range" and span.value[2] == "month"]
    if not starts:
        return None
    month_of_writing = written.replace(day=1)
    ahead = sorted(s for s in starts if s >= month_of_writing)
    return ahead[0] if ahead else max(starts)


def _category(before: str) -> str:
    words = [w for w in re.sub(r"[^\w\s'-]", " ", recognise.without_windows(before)).split() if w.lower() not in _FILLER and not w[0].isdigit()]
    return " ".join(words[-3:]).lower()


def _priced(note: dict, sentence: str, written: date, month: date) -> list[Amount]:
    """The priced amounts of one sentence ("Paid $45 for groceries")."""
    found: list[Amount] = []
    if _NOT_SPENDING.search(sentence):
        return found
    said = [m for m in recognise.measures(sentence) if m[0] == "money"]
    for i, measure in enumerate(said):
        start = said[i - 1].end if i else 0
        before = sentence[start:measure.at]
        #: "$84 on groceries this week and $35 on fuel": a figure that opens a new clause is for what follows it; the words
        #: before it are the last figure's (gold 15).
        new_clause = bool(i and _CLAUSE_END.search(before) and _AFTER.match(sentence[measure.end:]))
        category = "" if new_clause else _category(before)
        if not category and (after := _AFTER.match(sentence[measure.end:])):
            category = _category(after.group("what"))
        if not category:
            continue
        kind = "change" if _CHANGE.search(sentence) else "rate" if _RATE.search(sentence) else "spent"
        found.append(Amount(_said_month(sentence, written) or month, category, float(measure[1]), measure[2], kind,
                            note.get("id"), title_of(note), sentence.strip()))
    return found


def _labelled(note: dict, sentence: str, month: date, kind: str) -> list[Amount]:
    """The "Label number" clauses of one sentence of a money note."""
    found: list[Amount] = []
    for clause in _CLAUSES.split(sentence):
        hit = _LABELLED.match(clause)
        if not hit or _NOT_SPENDING.search(clause) or hit.group("label").strip().lower() in recognise.MONTH_NAMES:
            continue
        found.append(Amount(month, hit.group("label").strip().lower(), float(hit.group("n").replace(",", "")), "", kind,
                            note.get("id"), title_of(note), clause.strip(), True))
    return found


def _spent_list(note: dict, sentence: str, month: date, money: bool) -> list[Amount]:
    """The clauses of a spent list ("Spent 6.50 on coffee, 14 on lunch and 62 on petrol"), a row each. A clause with no
    verb of its own counts after one that was read, or in a money note; a spent clause that is not money
    ("Spent 3 hours on the deck and 2 on the fence") ends the list."""
    found: list[Amount] = []
    if _NOT_SPENDING.search(sentence):
        return found
    running = money
    for clause in _CLAUSES.split(sentence):
        hit = _SPENT_CLAUSE.match(clause)
        if _SPEND_VERB.search(clause):
            running = bool(hit)
        if not hit or not running:
            continue
        what = hit.group("what")
        #: "45 on groceries today": the day is the recogniser's to read, and no part of what it was for.
        said = [span.start for span in recognise.recognise(what, now=datetime.combine(month, datetime.min.time()))]
        what = what[:min(said)] if said else what
        if not _category(what):
            continue
        found.append(Amount(month, _category(what), float(hit.group("n").replace(",", "")),
                            hit.group("sign") or "", "spent", note.get("id"), title_of(note), clause.strip(), True))
    return found


def _money_note(note: dict, title: str) -> bool:
    filed = " ".join([title, str(note.get("category") or ""), *[str(t) for t in note.get("tags") or ()]])
    return bool(_MONEY_NOTE.search(filed) or re.search(r"[$£€¥]\s?\d", str(note.get("content") or "")))


def _in_goals(note: dict, title: str) -> bool:
    filed = " ".join([title, *[str(t) for t in note.get("tags") or ()]])
    return bool(re.search(r"\b(?:goals?|wishlist|targets?)\b", filed, re.I))


def _listed(note: dict, sentence: str, written: date, month: date, money: bool, priced: list[Amount]) -> list[Amount]:
    """The list reader's clauses of one sentence, less those the priced reader took ("Spent $6.50 on coffee,
    14 on lunch": the first is not read twice)."""
    listed = [r for r in _spent_list(note, sentence, _said_month(sentence, written) or month, money) if r.amount not in {p.amount for p in priced}]
    #: One clause left over is a sentence the older reader words better ("$84 in the week of...", gold 15); two or more
    #: are a list it cannot read, so they are claimed as lines.
    return listed if len(listed) >= 2 else [r._replace(line=False) for r in listed]


def of_note(note: dict) -> list[Amount]:
    """Every amount one note holds, in the order written. Kept by all it reads of the note (L-general-2440: 400
    notes a turn were 0.56 s of 2.1 s profiled), so an edited note is read afresh."""
    tags = tuple(str(t) for t in note.get("tags") or ())
    return list(_read_note(note.get("id"), str(note.get("title") or ""), str(note.get("content") or ""), str(note.get("category") or ""), tags, _written(note)))


@text_memo.lru(2048)
def _read_note(note_id, name: str, content: str, category: str, tags: tuple, written: date) -> tuple[Amount, ...]:  # noqa: ANN001
    note = {"id": note_id, "title": name, "content": content, "category": category, "tags": tags}
    title = title_of(note)
    if _in_goals(note, title):
        return ()
    month = _title_month(title, written) or written.replace(day=1)
    money = _money_note(note, title)
    kind = "budget" if re.search(r"\bbudget", title, re.I) else "spent"
    body = content
    if body.lstrip().startswith("#"):
        body = body.lstrip().split("\n", 1)[1] if "\n" in body.lstrip() else ""
    found: list[Amount] = []
    for sentence in _SPLIT.split(body):
        if not sentence.strip():
            continue
        priced = _priced(note, sentence, written, month)
        listed = _listed(note, sentence, written, month, money, priced)
        found.extend([*priced, *listed] or (_labelled(note, sentence, month, kind) if money else []))
    return tuple(found)


def of_notes(notes: list[dict]) -> list[Amount]:
    """Every amount the notes hold, oldest month first, a bare figure given the
    notebook's own currency sign."""
    rows = [row for note in notes or () for row in of_note(note)]
    signs = Counter(r.currency for r in rows if r.currency)
    sign = signs.most_common(1)[0][0] if signs else ""
    return sorted((r if r.currency else r._replace(currency=sign) for r in rows), key=lambda r: (r.month, r.note_id or 0))


def records(notes: list[dict]) -> list[Amount]:
    """`of_notes` with each month, category and figure once: a month's budget restating the standing
    rate ("Rent is $1,800 a month") is one record, the budget's. A payment is never such a restatement:
    two coffees at 6 in a month are two rows (L-chat-937)."""
    seen: set[tuple] = set()
    out = []
    for r in sorted(of_notes(notes), key=lambda r: (r.month, r.kind == "rate", r.note_id or 0)):
        if r.kind == "spent" or (r.month, r.category, r.amount) not in seen:
            seen.add((r.month, r.category, r.amount))
            out.append(r)
    return out


# The records as a table the query reader reads (composer_records, L-chat-631): "amounts over $100",
# "my three biggest expenses", "spending by category". Money's own words (a change over time, a month
# pivot, a total with its months) are `composer_money_rows`, which reads these same rows.
def _rows(fetch: Fetch, _today: date) -> list[dict]:
    notes = fetch.notes()
    named = {n.get("id"): n for n in notes}
    out = []
    for r in records(notes):
        note = named.get(r.note_id) or {}
        out.append({"date": r.month, "month": f"{r.month:%B %Y}", "category": r.category, "amount": r.amount, "kind": r.kind,
                     "note": r.note, "budget": r.kind == "budget", "spent": r.kind == "spent", "change": r.kind == "change",
                     "_unit": r.currency, "_note": r.note_id, "_link": f"[**{r.note}**](#/notes/{note.get('id', r.note_id)})"})
    return out


def _leaves(q: Query) -> bool:
    """A total or an average alone ("total spending", "total cost of the dentist") is `composer_money`'s, read off
    the sentences; the engine takes it with a group, a filter, a sort or a table."""
    return bool(q.agg) and not (q.group or q.where or q.sort or q.limit or q.join or q.shape == "table" or q.columns)


SOURCE = Source(
    name="money", noun=("amount", "amounts"),
    names=re.compile(r"\b(?:money|spend(?:ing)?|spent|expenses?|budgets?|amounts?|costs?|payments?|bills)\b", re.I),
    columns={"date": Column("Date", ("date", "when"), "date"),
             "month": Column("Month", ("month", "months"), "text"),
             "category": Column("Category", ("category", "categories", "what", "item", "items", "on"), "word"),
             "amount": Column("Amount", ("amount", "amounts", "cost", "price", "size", "value", "figure"), "number"),
             "kind": Column("Kind", ("kind", "type"), "word"),
             "note": Column("Note", ("note", "source"), "text")},
    default=("month", "category", "amount"), label="category", measure="amount", text=("category", "note"),
    flags={"budget": re.compile(r"\bbudget(?:ed|s)?\b", re.I), "change": re.compile(r"\b(?:went up|rose|raised|changed)\b", re.I)},
    rows=_rows, leaves=_leaves)
