"""Done on a plan an insight noticed (INBOX 1412): the job is done wherever it shows, not only in the insights."""

from __future__ import annotations

from tessellate.ai import factgraph, insights, learning, one_tick
from tessellate.core.database import DerivedFact


def done(session, body: dict) -> dict:  # noqa: ANN001
    """The plan is finished, in every note that says it and everywhere else it shows (`ai/one_tick.py`); its confirmed
    fact (if any) is removed. With `undo` it is open again and that fact is back."""
    insight = insights._from_payload(body)
    if insight.rule != "drift":
        raise ValueError("Only a plan can be marked done.")
    key, undo = insights.key(insight), bool(body.get("undo"))
    note_ids = insight.note_ids if undo else list(dict.fromkeys([*insight.note_ids, *_saying(session, key)]))
    followed = [one_tick.mark(session, i, str(insight.slots.get("plan") or ""), not undo) for i in note_ids]
    if undo:
        _confirmed_again(session, body.get("confirmed_id"))
    else:
        insights._retire(session, {key})
        if not any(f["promises"] or f["boxes"] or f["plans"] for f in followed):  # its words are in no note now
            learning.record(session, kind="dismiss_insight", subject={"key": key, "reason": "done"}, from_value=insight.text, excerpt=insight.text)
    session.flush()
    return {"key": key, "note_ids": note_ids, "said": "Open again" if undo else "Marked done"}


def _confirmed_again(session, fact_id: int | None) -> None:  # noqa: ANN001
    """The fact the plan had been confirmed as, back with it."""
    row = session.get(DerivedFact, fact_id) if fact_id else None
    if row is not None and row.kind == insights.CONFIRMED_KIND and row.deleted_at is not None:
        insights.restore_confirmed(session, row)


def _saying(session, key: str) -> list[int]:  # noqa: ANN001
    """The notes that say this plan."""
    return [
        note["id"] for note in insights.recent_notes(session)
        if any(insights._own_plan(note, fact) and insights.key(insights.Insight("drift", "", [], {"plan": fact.text})) == key for fact in factgraph.facts(note))
    ]
