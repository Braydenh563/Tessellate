"""Decisions as records, asked about like a database (L-chat-627, the owner
2026-12-13: "if I ask about multiple decisions or a list of the times I
changed a decision about a particular thing, can the composer comply and
provide my exact request??").

Every decision in the notes is read once into a `Decision`: the day, the
subject, the choice, the note, what it replaced. Read from a meeting's
Decisions section (`entry.meetings.section_items`) and from sentences that
decide ("Decided to use MongoDB for the reporting service", "Changed my mind:
we use Postgres, not MongoDB, for ...", "Back to MongoDB for ...", "We decided
to hire a contractor for testing"). Decisions on one subject are a thread,
oldest first; a later choice that differs replaces the one before it.

A question is read by `composer_records` (subject, period, order, first or last,
count, only the changes or the reversed ones, meetings only, list or table
with its columns) and answered from the records alone. A plain "what did I
decide about X" stays with the supersede answer (`supersede`, L-chat-485):
this answers when the wording asks for more than one plain answer. With a
model up the same answer is the turn's (decision 75 parity).
"""

from __future__ import annotations

import re
from dataclasses import dataclass, replace
from datetime import date

from tessellate.ai import composer_frame, composer_records, factgraph, realise
from tessellate.core.sentence_end import SENTENCE_GAP
from tessellate.search import query as query_understanding

#: The words that say a question is about decisions; never part of its subject.
KIND = re.compile(
    r"\b(?:decisions?|decid(?:e|ed|ing)|cho(?:ose|se|sen)|(?<!multiple )choices?|picks?|picked|mind|minds|settled on"
    #: "How do I reverse a list" is no decision.
    r"|reversed|reversals?|(?:did|have|had|that) (?:i|we)(?: \w+){0,2} revers\w+|went back on|go back on)\b"
    r"|\A(?:which|what) [\w -]{2,40} did (?:we|i) (?:finally )?go with\b", re.I)
#: "Which database did we choose" names its subject before the verb; "which decisions did I reverse" names the kind, no subject.
_WHICH = re.compile(r"^(?:which|what) (?!(?:[\w-]+ )*?(?:decisions?|choices?|options?)\b)(?P<s>[\w -]{2,40}?) (?:did|have|had|was|were|is|are|do) ", re.I)
#: The kind's own column word, beside the shared ones.
WORDS = {"choice": ("choice", "choices", "decision", "decisions", "option", "what i chose", "what i decided")}
_DEFAULT_COLUMNS = ("date", "subject", "choice", "replaced", "note")
COLUMNS_WORDS = composer_records.COLUMNS
_HEADERS = {"date": "Date", "subject": "Subject", "choice": "Choice", "replaced": "Replaced", "note": "Note"}

_PICK = re.compile(
    r"\b(?:decided to use|decided on|decided to go with|chose|picked|going with|go with|settled on|(?:we|i) (?:now |will )?use|back to|switch(?:ed)? to)\s+(?!(?:it|that|this|them|these|those)\b)"
    r"(?P<v>[\w.+-]+)(?:,?\s+not\s+(?P<x>[\w.+-]+),?)?\s+for\s+(?P<s>[^,;]{3,80})", re.I)
#: "We chose Stripe because the fees are lower": a choice said with no "for"; its subject is what the note is called.
_CHOSE = re.compile(r"\b(?:we|i)(?:'ve| have)? (?:finally |all )?(?:chose|chosen|decided on|settled on|went with)\s+(?!to\b|not\b|it\b|that\b)(?P<v>[^,;]{2,60}?)(?P<why>\s+(?:because|since|over|instead of)\b.*)?$", re.I)
#: "Decision: Postgres over Mongo" is the whole of it, in the note's own name.
_TITLED = re.compile(r"^\W*(?:decision|decided)\s*[:\-–]\s*(?P<a>\S.*?)\W*$", re.I)
_ACT = re.compile(r"\b(?:decided|agreed) to (?P<a>[^,;]{3,120})", re.I)
_MOVE = re.compile(r"^(?P<s>.{2,60}?)\s+(?:moves?|moved|changes?|changed|goes|went|shifts?|shifted|is|are|will be)\s+(?:to\s+)?(?P<v>.{2,80})$", re.I)
_CHANGED = re.compile(r"^\s*(?:changed (?:my|our) mind|back to|switch(?:ed)? (?:back )?to|on second thought)", re.I)
_STOP = frozenset("the my our a an of for to".split())


@dataclass(frozen=True)
class Decision:
    day: date
    subject: str
    choice: str
    #: The choice as one phrase ("MongoDB for the reporting service").
    said: str
    note: dict
    rest: str = ""
    replaced: str = ""
    changed: bool = False
    meeting: bool = False
    #: The record that later replaced this one, filled when the thread is read.
    by: Decision | None = None


def _day(note: dict) -> date | None:
    made = note.get("created_at")
    if hasattr(made, "date"):
        return made.date() if callable(made.date) else made
    try:
        return date.fromisoformat(str(made or "")[:10])
    except ValueError:
        return None


def _bare(subject: str) -> str:
    return re.sub(r"^(?:the|my|our)\s+", "", subject.strip(" ."), flags=re.I)


def _from_pick(found: re.Match, sentence: str, day: date, note: dict, rest: str) -> Decision:
    whole = found.group("s").strip(" .")
    owner = whole.split("'s ", 1)[0]
    return Decision(day, _bare(owner), found.group("v"), f"{found.group('v')} for {whole}", note, rest=rest,
                    replaced=found.group("x") or "", changed=bool(_CHANGED.search(sentence) or found.group("x")))


def _from_act(found: re.Match, day: date, note: dict, rest: str) -> Decision:
    act = found.group("a").strip(" .")
    head, _sep, tail = act.rpartition(" for ")
    return Decision(day, _bare(tail) if head else act, head or act, act, note, rest=rest)


def _sentence(sentence: str, day: date, note: dict) -> Decision | None:
    clauses = [c.strip() for c in sentence.split(";") if c.strip()]
    for i, clause in enumerate(clauses):
        rest = "; ".join(clauses[:i] + clauses[i + 1:]).rstrip(".")
        if found := _PICK.search(clause):
            return _from_pick(found, clause, day, note, rest)
        if found := _ACT.search(clause):
            return _from_act(found, day, note, rest)
    return None


def _item(item: str, day: date, note: dict) -> Decision:
    text = item.strip(" .")
    moved = _MOVE.match(text)
    subject, choice = (moved.group("s"), moved.group("v")) if moved else (text, text)
    return Decision(day, _bare(subject), choice, text, note, meeting=True)


def _meeting(note: dict) -> bool:
    from tessellate.entry import meetings

    tags = [str(t).lower() for t in note.get("tags") or []]
    return meetings.is_meeting(str(note.get("content") or ""), tags) or "meetings" in tags


def of_note(note: dict) -> list[Decision]:
    """The decisions one note holds: its Decisions section's items, else each sentence that decides."""
    from tessellate.entry import meetings

    day = _day(note)
    content = str(note.get("content") or "")
    if day is None or note.get("archived") or note.get("draft"):
        return []
    items = meetings.section_items(content, meetings.DECISIONS)
    if items:
        return [_item(i, day, note) for i in items if i.strip()]
    met = _meeting(note)
    sentences = [s.strip() for s in SENTENCE_GAP.split(content) if s.strip()]
    found = [d for s in sentences if (d := _sentence(s, day, note))] or _named(sentences, day, note)
    return [replace(d, meeting=met) for d in found]


def _named(sentences: list[str], day: date, note: dict) -> list[Decision]:
    """The decision a note is named or tagged as, else the first choice it says with no "for"."""
    title = _TITLED.match(sentences[0]) if sentences else None
    if title:
        return [Decision(day, _bare(title.group("a")), title.group("a"), title.group("a"), note)]
    for sentence in sentences:
        if chose := _CHOSE.search(sentence.rstrip(".")):
            choice = chose.group("v").strip()
            return [Decision(day, composer_frame.link_text(note), choice, choice + (chose.group("why") or ""), note)]
    tagged = {str(t).lower().strip("#") for t in note.get("tags") or []} & {"decision", "decisions"}
    return [_item(sentences[0], day, note)] if tagged else []


def _terms(text: str) -> frozenset[str]:
    return frozenset(w for w in query_understanding.search_terms(text) if w not in _STOP)


def _same(a: frozenset, b: frozenset) -> bool:
    if not a or not b:
        return False
    shared = len(a & b)  # one set inside the other, or most words shared
    return shared == min(len(a), len(b)) or shared >= 0.6 * len(a | b)


def threads(notes: list[dict]) -> list[list[Decision]]:
    """Every decision, grouped by subject, each thread oldest first, each record knowing what it replaced and what
    replaced it."""
    found = sorted((d for n in notes for d in of_note(n)), key=lambda d: (d.day, d.note.get("id") or 0))
    groups: list[tuple[frozenset, list[Decision]]] = []
    for d in found:
        key = _terms(d.subject)
        home = next((g for g in groups if _same(g[0], key)), None)
        if home is None:
            groups.append((key, [d]))
        else:
            home[1].append(d)
    return [_linked(g[1]) for g in groups]


def _linked(thread: list[Decision]) -> list[Decision]:
    out: list[Decision] = []
    for d in thread:
        before = out[-1] if out else None
        if before and before.choice.lower() != d.choice.lower():
            d = replace(d, replaced=d.replaced or before.choice)
        out.append(d)
    return [replace(d, by=out[i + 1]) if i + 1 < len(out) and out[i + 1].replaced else d for i, d in enumerate(out)]


def _haystack(thread: list[Decision]) -> frozenset[str]:
    words: set[str] = set()
    for d in thread:
        words |= _terms(" ".join((d.subject, d.said, d.rest, composer_frame.link_text(d.note), " ".join(d.note.get("tags") or []))))
    return frozenset(words)


def _kept(d: Decision, q: composer_records.Query) -> bool:
    """Whether one record passes the query's source, period and changes filters."""
    if q.source == "meeting" and not d.meeting:
        return False
    if q.start and q.end and not q.start <= d.day <= q.end:
        return False
    return {"changes": bool(d.replaced), "reversed": bool(d.by)}.get(q.only, True)


def matching(q: composer_records.Query, notes: list[dict]) -> list[Decision]:
    """The records `q` asks for, oldest first, before order and pick."""
    asked = _terms(q.subject)
    found = [t for t in threads(notes) if not asked or asked <= _haystack(t)]
    return sorted((d for t in found for d in t if _kept(d, q)), key=lambda d: d.day)


# --- saying it -------------------------------------------------------------------------------


def _link(d: Decision) -> str:
    return f"[**{composer_frame.link_text(d.note)}**](#/notes/{d.note.get('id')})"


def _when(d: Decision, today: date) -> str:
    return realise.say_day(d.day, today, weekday=False)


def _line(d: Decision, q: composer_records.Query, today: date) -> str:
    said = d.said
    if q.only == "reversed" and d.by:
        said += f", replaced on {_when(d.by, today)} by {d.by.said}"
    elif d.replaced:
        said += f", replacing {d.replaced}"
    if d.rest:
        said += f" ({d.rest})"
    return f"{_when(d, today)}: {said} {_link(d)}"


def _scope(q: composer_records.Query) -> str:
    parts = [f"about {q.subject}" if q.subject else "", "from meetings" if q.source else "", q.period]
    return " ".join(p for p in parts if p) or "in your notes"


def _times(n: int) -> str:
    return {1: "once", 2: "twice"}.get(n, f"{realise.count_word(n)} times")


def _lead(rows: list[Decision], q: composer_records.Query, order: str) -> str:
    scope = _scope(q)
    if q.only == "changes":
        about = f" about {q.subject}" if q.subject else ""
        return f"You changed your mind{about} {_times(len(rows))}{' ' + q.period if q.period else ''}, {order} first:"
    if q.only == "reversed":
        return f"You reversed {realise.counted(len(rows), 'decision')} {scope}, {order} first:"
    return f"{realise.counted(len(rows), 'decision').capitalize()} {scope}, {order} first:"


def _counted(rows: list[Decision], q: composer_records.Query, today: date) -> str:
    if q.only == "changes":
        about = f" about {q.subject}" if q.subject else ""
        each = [f"on {_when(d, today)}, from {d.replaced} to {d.said}" for d in rows]
        return f"You changed your mind{about} {_times(len(rows))}{' ' + q.period if q.period else ''}: {realise.join_items(each)}."
    noun = "decision you reversed" if q.only == "reversed" else "decision"
    nouns = "decisions you reversed" if q.only == "reversed" else "decisions"
    each = [f"{d.said} ({_when(d, today)})" for d in rows]
    return f"{realise.counted(len(rows), noun, nouns).capitalize()} {_scope(q)}: {realise.join_items(each)}."


def _picked(rows: list[Decision], q: composer_records.Query, today: date) -> str:
    d = rows[0] if q.pick == "first" else rows[-1]
    about = f" about {q.subject}" if q.subject else ""
    return f"Your {q.pick} decision{about} was on {_when(d, today)}: {d.said} {_link(d)}."


def _cells(d: Decision, today: date) -> dict[str, str]:
    return {"date": _when(d, today), "subject": d.subject, "choice": d.choice + (f" ({d.rest})" if d.rest else ""),
            "replaced": d.replaced, "note": _link(d)}


def _table(rows: list[Decision], q: composer_records.Query, order: str, today: date) -> str:
    keys = q.columns or _DEFAULT_COLUMNS
    cells = [{k: _cells(d, today)[k] for k in keys} for d in rows]
    return _lead(rows, q, order) + "\n\n" + realise.table(cells, _HEADERS)


def said(q: composer_records.Query, notes: list[dict], today: date, rows: list[Decision] | None = None) -> str:
    """The answer to `q` over the notes' decisions (or over `rows`, already picked), in the shape asked."""
    rows = matching(q, notes) if rows is None else rows
    if not rows:
        return f"I found no decisions {_scope(q)}." if not q.only else f"I found no {'change of mind' if q.only == 'changes' else 'reversed decision'} {_scope(q)}."
    if q.count:
        return _counted(rows, q, today)
    if q.pick:
        return _picked(rows, q, today)
    order = q.order or ("oldest" if q.only else "newest")
    #: Stable, so two decisions of one day keep the order the note wrote them in.
    rows = rows if order == "oldest" else sorted(rows, key=lambda d: d.day, reverse=True)
    if q.shape == "table":
        return _table(rows, q, order, today)
    return _lead(rows, q, order) + "\n\n" + "\n".join(f"- {_line(d, q, today)}" for d in rows)


def rows(fetch: composer_records.Fetch, _today: date) -> list[dict]:
    """Every decision as a row for the query engine (a sort, a limit, a group, a filter the kind's words do not answer)."""
    return [{"date": d.day, "subject": d.subject, "choice": d.choice + (f" ({d.rest})" if d.rest else ""), "replaced": d.replaced,
             "note": composer_frame.link_text(d.note), "said": d.said, "meeting": d.meeting, "changes": bool(d.replaced), "reversed": bool(d.by),
             "_note": d.note.get("id"), "_link": _link(d)} for t in threads(fetch.notes()) for d in t]


def _settled(q: composer_records.Query, notes: list[dict], today: date) -> str | None:
    """A plain question on a subject whose decision changed: the latest, what it replaced, and where that was (L-chat-635).
    Asked by the decision's own subject ("the reporting service") the supersede reader answers (L-chat-485); this one
    answers the subject only its notes name ("the database", from a note titled Database choice)."""
    rows = matching(q, notes)
    if not rows or not rows[-1].replaced or _terms(q.subject) <= _terms(rows[-1].subject):
        return None
    d = rows[-1]
    before = next(b for b in reversed(rows[:-1]) if b.by or b is rows[-2])
    rest = f" ({d.rest})" if d.rest else ""
    return (f"The latest decision about {q.subject}: {d.said}, which replaced {d.replaced} on {_when(d, today)}{rest} {_link(d)}.\n\n"
            f"Before that, on {_when(before, today)}: {before.said} {_link(before)}.")


def _of_kind(q: composer_records.Query, notes: list[dict], today: date) -> str | None:
    """The decisions whose choice is the kind of thing asked about, for a word no note says: "Postgres over Mongo" is about
    the database (L-general-3261). The kinds are the filing taxonomy's own lists, the one place that knows them."""
    asked = _terms(q.subject)
    if not asked or any(asked & _terms(str(n.get("content") or "")) for n in notes):
        return None
    rows = [d for d in sum(threads(notes), []) if _kept(d, q) and not d.by and factgraph.is_a(q.subject, d.choice)]
    q = replace(q, subject=f"the {q.subject}" if _WHICH.match(q.text) else q.subject)
    if len(rows) == 1:
        return f"Your decision about {q.subject} was on {_when(rows[0], today)}: {rows[0].said} {_link(rows[0])}."
    return said(q, [d.note for d in rows], today, rows) if rows else None


def _say(q: composer_records.Query, fetch: composer_records.Fetch, today: date) -> str | None:
    if not (q.structured or q.count):
        notes = fetch.notes()
        return (_settled(q, notes, today) if q.subject else None) or _of_kind(q, notes, today)
    return said(q, fetch.notes(), today)


C = composer_records.Column
SOURCE = composer_records.Source(
    name="decisions", noun=("decision", "decisions"), names=KIND, rows=rows, say=_say,
    columns={"date": C("Date", COLUMNS_WORDS["date"], "date"), "subject": C("Subject", COLUMNS_WORDS["subject"], "word"),
             "choice": C("Choice", WORDS["choice"], "text"), "replaced": C("Replaced", COLUMNS_WORDS["replaced"], "text"),
             "note": C("Note", COLUMNS_WORDS["note"], "text")},
    default=_DEFAULT_COLUMNS, label="said", link="note", leading=_WHICH, text=("subject", "said", "note"))


def read(question: str, today: date) -> composer_records.Query | None:
    """The query a decision question asks, or None when it is not about decisions or asks one plain thing."""
    if not KIND.search(question or ""):
        return None
    q = composer_records.read(question, today, kind=KIND, words=WORDS)
    plural = re.search(r"\bdecisions\b|\bchoices\b|\btimes\b", question, re.I)
    return q if (q.structured or plural) else None

