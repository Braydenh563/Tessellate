"""The day's digest the dashboard opens with (CHAT_PLAN section 2, the
dashboard row): what is due, the open questions, what changed since
yesterday and the topics gone quiet, composed by the engine with no model,
in the realiser's voice.

Every line says its kind: a `count` (a number the
notebook's rows give, each listed in `counts`, and no other number) or a `quote` (words copied from one
note or one reminder, with where they came from), or a `record` (a number the person keeps, gone past
every reading before it, `ai/kept_numbers_store.records`), or a `meeting` of today (its title, time and who is coming). Nothing is summarised,
inferred or paraphrased, so a line can always be checked against its
source; `tests/test_day_digest.py` checks every one.
"""

from __future__ import annotations

import logging
import re
from collections.abc import Callable
from datetime import datetime, time, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from tessellate.core import clock
from tessellate.ai import due_summary, kept_numbers_store, meetings_today, questions, realise
from tessellate.ai.reminder_private import reminder_texts
from tessellate.core.database import Category, Entry, Reminder
from tessellate.entry.manager_text import PICTURE, unpictured

logger = logging.getLogger(__name__)

#: A topic is quiet when its newest note is older than this.
QUIET_DAYS = 30
#: A topic with fewer notes than this is not one anybody keeps up.
QUIET_MIN_NOTES = 3
#: Quoted lines per part, so the digest stays a glance.
QUOTES = 2
QUOTE_CHARS = 90


def _after_frontmatter(lines: list[str]) -> list[str]:
    """The lines after a leading `---` block, or all of them when it never closes."""
    if not lines or lines[0].strip() != "---":
        return lines
    for index, line in enumerate(lines[1:], 1):
        if line.strip() in ("---", "..."):
            return lines[index + 1 :]
    return lines[1:]


#: A list item's mark, with its checkbox: how the line is drawn, not its words.
_LIST_MARK = re.compile(r"^[-*+][ \t]+(?:\[[ xX]\][ \t]+)?")


def _first_line(text: str) -> str:
    """The first line with words in it, after any frontmatter: a rule (`---`, `***`)
    or a bare mark is not something to quote (audit 1031 Z16), and a table's row
    reads as its cells, as it does in every other list."""
    for line in _after_frontmatter(unpictured(text or "", PICTURE).splitlines()):
        line = _LIST_MARK.sub("", line.strip().lstrip("#").strip(), count=1)
        if line.startswith("|"):
            line = " · ".join(cell.strip() for cell in line.split("|") if cell.strip())
        if any(ch.isalnum() for ch in line):
            return line
    return ""


#: How much of a note's start names it: a 450k-character one-line note cost 7.8 ms a quote to split (L-general-2100).
HEAD_SCAN_CHARS = 4_000


def _head(content: str) -> str:
    """The first line as a name: a note with a heading keeps it; one without is
    named by its first six words, not quoted whole (G12: 81 characters seen)."""
    content = (content or "")[:HEAD_SCAN_CHARS]
    line = _first_line(content)
    if content.lstrip().startswith("#") or len(line.split()) <= 8:
        return line
    return " ".join(line.split()[:6]).rstrip(",;:") + "…"


def _cut(text: str) -> str:
    return realise.cut_title(text, QUOTE_CHARS)


_LISTED = (
    Entry.is_deleted == False,  # noqa: E712
    Entry.is_draft == False,  # noqa: E712
    Entry.is_board == False,  # noqa: E712
    Entry.is_private == False,  # noqa: E712
)


def _notes():
    return select(Entry).where(*_LISTED)


def _due(session: Session, now: datetime) -> list[dict]:
    end = clock.naive_utc(datetime.combine(now.date(), time.max, tzinfo=now.tzinfo))
    rows = session.scalars(
        select(Reminder)
        .where(Reminder.done == False, Reminder.deleted_at.is_(None), Reminder.due_at <= end)  # noqa: E712
        .order_by(Reminder.due_at)
    ).all()
    if not rows:
        return []
    #: The count is `due_summary`'s, the rule every surface shares (audit 2 G3).
    counted = due_summary.of(rows, now)
    today, late = counted.today, counted.overdue
    parts = []
    if today:
        parts.append(f"{realise.count_noun(today, 'reminder')} due today")
    if late:
        parts.append(f"{realise.count_word(late)} overdue")
    lines = [{"part": "due", "kind": "count", "text": " and ".join(parts).capitalize() + ".",
              "counts": [n for n in (today, late) if n], "links": parts,
              #: What each counted part opens: the first of them, in its list (L-general-3326).
              "opens": [first[0].id for first in (
                  [r for r in rows if due_summary.day_of(r, now) == now.date()], [r for r in rows if (due_summary.day_of(r, now) or now.date()) < now.date()]) if first]}]
    texts = reminder_texts(session, rows)
    lines.extend({"part": "due", "kind": "quote", "quote": _cut(texts[row.id]), "source": {"reminder_id": row.id},
                  "text": f"“{_cut(texts[row.id])}”"} for row in rows[:QUOTES])
    return lines


def _questions(session: Session) -> list[dict]:
    page = questions.listing(session, state="open", limit=QUOTES)
    total = page["counts"]["open"]
    if not total:
        return []
    verb = "is" if total == 1 else "are"
    lines = [{"part": "questions", "kind": "count", "counts": [total], "links": [realise.count_noun(total, "question")],
              "text": f"{realise.count_noun(total, 'question').capitalize()} in your notes {verb} still open."}]
    for item in page["items"]:
        said = _cut(item["display"] or item["text"])
        lines.append({"part": "questions", "kind": "quote", "quote": said,
                      "source": {"entry_id": item["entry_id"], "question_id": item["id"]}, "text": f"“{said}”"})
    return lines


def _changed(session: Session, now: datetime) -> list[dict]:
    since = clock.naive_utc(now) - timedelta(days=1)
    made = session.scalars(_notes().where(Entry.created_at >= since).order_by(Entry.created_at.desc())).all()
    #: `edited_at`, not `updated_at`: date reading, filing, embeddings and housekeeping
    #: all move `updated_at`, and none of them is the person editing (INBOX 1569).
    edited = session.scalars(
        _notes().where(Entry.created_at < since, Entry.edited_at >= since).order_by(Entry.edited_at.desc())
    ).all()
    if not made and not edited:
        return []
    made.sort(key=lambda entry: bool(entry.source_path))  # what the person wrote is quoted first
    came = sum(bool(entry.source_path) for entry in made)
    kinds = [(n, how) for n, how in ((len(made) - came, "written"), (came, "brought in"), (len(edited), "edited")) if n]
    said = [f"{realise.count_noun(n, 'note')} {how}" for n, how in kinds]
    lines = [{"part": "changed", "kind": "count", "counts": [n for n, _how in kinds], "links": said,
              "text": (realise.join_items(said) + " since this time yesterday.").capitalize()}]
    shown = 0
    for entry in (made + edited)[:QUOTES]:
        head = _cut(_head(entry.content))
        if head:
            shown += 1
            lines.append({"part": "changed", "kind": "quote", "quote": head, "source": {"entry_id": entry.id},
                          "text": f"“{head}”"})
    #: The list agrees with its count: what the quotes leave out is said (INBOX 1569).
    rest = len(made) + len(edited) - shown
    if rest > 0:
        lines.append({"part": "changed", "kind": "more", "counts": [rest],
                      "links": [f"{realise.count_word(rest)} more note{'' if rest == 1 else 's'}"],
                      "text": f"And {realise.count_word(rest)} more note{'' if rest == 1 else 's'}."})
    return lines


def _quiet(session: Session, now: datetime) -> list[dict]:
    newest = func.max(Entry.created_at)
    rows = session.execute(
        select(Category.name, func.count(Entry.id), newest)
        .select_from(Entry)
        .join(Category, Category.id == Entry.category_id)
        .where(*_LISTED)
        .group_by(Category.name)
        .having(func.count(Entry.id) >= QUIET_MIN_NOTES)
        .order_by(newest)
    ).all()
    lines = []
    for name, count, last in rows:
        days = (due_summary.wall(now, now).date() - due_summary.wall(last, now).date()).days
        if days < QUIET_DAYS:
            continue
        lines.append({"part": "quiet", "kind": "count", "counts": [days, count], "category": name, "links": [name, realise.count_noun(days, "day"), realise.count_noun(count, "note")],
                      "text": f"{name}: no new note in {realise.count_noun(days, 'day')} ({realise.count_noun(count, 'note')} in all)."})
        if len(lines) >= QUOTES:
            break
    return lines


def _numbers(session: Session, now: datetime) -> list[dict]:
    """The kept numbers that reached a new end, said and never judged. Not a `count`: no model rewords a reading."""
    if not kept_numbers_store.at_hand(session):
        return []
    return [
        {"part": "numbers", "kind": "record", "key": r["key"], "links": [r["label"]],
         "text": f"{r['label']}: {r['said']} {'today' if r['today'] else 'yesterday'}, the {r['word']} of {r['count']} readings."}
        for r in kept_numbers_store.records(session, clock.naive_utc(now).date())[:QUOTES]
    ]


def compose(session: Session, now: datetime) -> dict:
    """The digest's lines in the order the widget shows them, and an
    empty-day line when there is nothing to say."""
    lines = meetings_today.digest(session, now.date(), QUOTES) + _due(session, now)
    lines += _questions(session) + _changed(session, now) + _numbers(session, now) + _quiet(session, now)
    return {"lines": lines, "empty": _empty(session, now) if not lines else ""}


#: A refined line is one sentence, so a rambling reply is refused by length.
REFINE_CHARS = 160
REFINE_PROMPT = (
    "Reword this one dashboard line so it reads warmly, as one short sentence. "
    "Keep every number and every word of it that names a thing; add no number, no fact. Reply with the sentence only.\n\n"
)


def _digits(text: str) -> list[str]:
    return sorted(re.findall(r"\d+", text))


def refine(lines: list[dict], say: Callable[[str], str]) -> list[dict]:
    """The count lines reworded by a model, each only when the reworded one keeps
    the engine's numbers exactly and every phrase the dashboard links
    (CHAT_PLAN decision 53: the model proposes, the engine decides). A quote is
    never sent, nor a quiet category, which the card draws as a row of its facts. A model that fails, or a line that does not pass, leaves the
    engine's line; a taken one carries `engine_text` so the page can show both.

    One failure ends it: the next call failed in a millisecond on the client's
    down mark, or waited as long again on a model that had just not answered
    (owner's log, 2026-11-30, INBOX 1848 b)."""
    out = []
    failed = False
    for line in lines:
        if failed or line.get("part") == "quiet" or line.get("kind") != "count" or not line.get("text"):
            out.append(line)
            continue
        try:
            reply = " ".join((say(REFINE_PROMPT + line["text"]) or "").split())
        except Exception as exc:  # noqa: BLE001  # no model, a failed one: the engine's own line stands
            logger.info("day digest: the model could not reword a line, the engine's lines stand (%s)", type(exc).__name__)
            failed = True
            out.append(line)
            continue
        kept = bool(reply) and len(reply) <= REFINE_CHARS and _digits(reply) == _digits(line["text"]) and all(link.lower() in reply.lower() for link in line.get("links") or [])
        out.append({**line, "text": reply, "engine_text": line["text"]} if kept else line)
    return out


def _empty(session: Session, now: datetime) -> str:
    """The quiet day's line, with the next thing coming when there is one."""
    end = clock.naive_utc(datetime.combine(now.date(), time.max, tzinfo=now.tzinfo))
    row = session.scalars(
        select(Reminder).where(Reminder.done == False, Reminder.deleted_at.is_(None), Reminder.due_at > end).order_by(Reminder.due_at).limit(1)  # noqa: E712
    ).first()
    if row is None:
        return "Nothing is due and nothing changed since yesterday."
    day = due_summary.wall(row.due_at, now)
    return f"Nothing is due today. Next up: {_cut(reminder_texts(session, [row])[row.id])}, {day:%A} {realise.day_and_month(day)}."
