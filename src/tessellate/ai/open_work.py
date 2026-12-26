"""The one reader of open work beyond the notes' own boxes (L-chat-745): an unticked line in a live document and a
goal's unfinished step. "What is left", "show my open tasks" and "how many open items" all read this, so the list
and the count cannot disagree. Notes are read where they already were (`study.open_tasks`)."""

from __future__ import annotations

import re
from datetime import date, datetime
from typing import NamedTuple

from sqlalchemy.orm import Session

from tessellate.ai import study
from tessellate.core.lazyre import lazy_compile

GOALS = "#/notes/goals"
DOCUMENTS_READ = 200

_NUMBERS = ("one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten")
_N = rf"\d{{1,2}}|{'|'.join(_NUMBERS)}"
_WHAT = r"tasks?|to[- ]?dos?|(?:check)?list items?|open items?"
#: "the oldest tasks", "which task has been open the longest", "my newest checklist items" (L-chat-7412).
_BY_AGE = lazy_compile(
    rf"^(?:(?:what|which)(?: is| are)?|show(?: me)?|list|give me|tell me|find)?\s*(?:my |the )?(?:(?P<n>{_N}) )?"
    r"(?:(?P<old>oldest|earliest|longest[- ](?:standing|open|running|waiting))|newest|latest|most recent)"
    rf"(?: (?P<m>{_N}))?(?: open| unticked| unfinished| unchecked)? (?P<what>{_WHAT})[\s?.!]*$"
    rf"|^(?:what|which) (?P<held>{_WHAT}) has (?:been )?(?:open|waiting|left|unticked|on (?:my |the )?list)(?: for)? the longest[\s?.!]*$",
    re.I,
)


class AgeAsk(NamedTuple):
    oldest: bool
    count: int
    boxes_only: bool  # "checklist items": the boxes, no reminders


def age_ask(question: str, many: int) -> AgeAsk | None:
    """Open work asked for by its age: one thing for a singular, else up to `many`."""
    found = _BY_AGE.match(" ".join((question or "").split()))
    if not found:
        return None
    what = (found["held"] or found["what"]).lower()
    said = (found["n"] or found["m"] or "").lower()
    count = int(said) if said.isdigit() else _NUMBERS.index(said) + 1 if said else many if what.endswith("s") else 1
    return AgeAsk(bool(found["held"] or found["old"]), max(1, count), "list item" in what)


def aged(ask: AgeAsk, reminders: list[dict], tasks: list[tuple[str, dict]], name_of, day_said) -> str:  # noqa: ANN001
    """Reminders still waiting and unticked lines in order of when each was added; a line has its note's date."""
    rows = [(r["created_at"], f"- {str(r.get('text') or '').strip()} (reminder, added {day_said(r['created_at'].date())})")
            for r in ([] if ask.boxes_only else reminders) if isinstance(r.get("created_at"), datetime)]
    rows += [(n["created_at"], f"- {task} ([{name_of(n)}](#/notes/{n['id']}), {day_said(n['created_at'].date())})")
             for task, n in tasks if isinstance(n.get("created_at"), (date, datetime)) and not n.get("archived")]
    if not rows:
        return ""
    rows.sort(key=lambda r: r[0], reverse=not ask.oldest)
    shown = rows[:ask.count]
    kind = "checklist item" if ask.boxes_only else "task"
    end = "oldest" if ask.oldest else "newest"
    head = f"Your {end} open {kind}:" if len(shown) == 1 else f"Your {end} open {kind}s, {end} first:"
    return "\n".join([head, "", *(line for _, line in shown)])


class OpenItem(NamedTuple):
    text: str
    where: str  # the markdown link of the document or goal the item is in


def in_documents(session: Session) -> list[OpenItem]:
    from tessellate.repo import documents as documents_repo  # noqa: PLC0415

    out: list[OpenItem] = []
    for d in documents_repo.live(session, limit=DOCUMENTS_READ, file_type="md"):
        title = (d.title or "Untitled").replace("[", "(").replace("]", ")")
        out += [OpenItem(t, f"[{title}](#/docs/{d.id})") for t in study.open_tasks(d.content or "")]
    return out


def in_goals(goals: list[dict]) -> list[OpenItem]:
    """The unticked steps of the goals and lists not yet achieved."""
    return [OpenItem(str(i.get("text") or "").strip(), f"[{str(g.get('title') or 'Goal').replace('[', '(').replace(']', ')')}]({GOALS})")
            for g in goals or [] if not g.get("done_at") for i in g.get("items") or [] if not i.get("done") and str(i.get("text") or "").strip()]


def beyond_notes(session: Session, goals: list[dict]) -> list[OpenItem]:
    return [*in_documents(session), *in_goals(goals)]


def linked(tasks: list[tuple[str, dict]], more, name_of) -> list[tuple[str, str]]:  # noqa: ANN001
    """The notes' open lines as (text, link), then `more()`'s (documents and goal steps): the one list "what is left" shows."""
    return [(t, f"[{name_of(n)}](#/notes/{n['id']})") for t, n in tasks] + [tuple(i) for i in (more() if callable(more) else [])]
