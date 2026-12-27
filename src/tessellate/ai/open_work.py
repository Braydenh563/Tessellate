"""The one reader of open work beyond the notes' own boxes (L-chat-745): an unticked line in a live document and a
goal's unfinished step. "What is left", "show my open tasks" and "how many open items" all read this, so the list
and the count cannot disagree. Notes are read where they already were (`study.open_tasks`)."""

from __future__ import annotations

from typing import NamedTuple

from sqlalchemy.orm import Session

from tessellate.ai import study

GOALS = "#/notes/goals"
DOCUMENTS_READ = 200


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
