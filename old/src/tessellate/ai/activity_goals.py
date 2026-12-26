"""Goals in the activity recap (lane DT, the owner: "what did I do today" names
what was completed, goals included): goals set and reached, and their steps
ticked off, as `activity` rows (when, doing, kind, said)."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from tessellate.ai import realise


def events(session: Session, lo: datetime, hi: datetime, inside) -> list[tuple[datetime, str, str, str]]:  # noqa: ANN001
    """Goals set and reached, and their steps ticked off (lane DT: "what did I do today" leaves none out)."""
    from tessellate.core.database import Goal, GoalItem

    out: list[tuple[datetime, str, str, str]] = []
    goals = session.scalars(select(Goal).where(((Goal.done_at >= lo) & (Goal.done_at < hi)) | ((Goal.created_at >= lo) & (Goal.created_at < hi)))).all()
    for goal in goals:
        said = f"**{realise.cut_title((goal.title or '').strip() or 'Untitled', 80)}**"
        if made := inside(goal.created_at):
            out.append((made, "made", "goal", said))
        if goal.kind == "goal" and (done := inside(goal.done_at)):
            out.append((done, "done", "goal", said))
    items = session.execute(select(GoalItem.text, GoalItem.done_at, Goal.title).join(Goal, Goal.id == GoalItem.goal_id).where(GoalItem.done_at >= lo, GoalItem.done_at < hi)).all()
    for text, done_at, title in items:
        if done := inside(done_at):
            out.append((done, "done", "step", f"{realise.cut_title((text or '').strip(), 80)} ({realise.cut_title(title or '', 40)})"))
    return out
