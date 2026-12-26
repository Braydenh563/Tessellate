"""Confirmed cards that rest on the same notes: named, merged, unmerged (L-ui-modernisation-311).
Split from `insights.py` (its file-size cap); the habit test is `insights.same_habit`."""

from __future__ import annotations

from tessellate.ai import insights


def twins_of(row, peers: list) -> list[dict]:  # noqa: ANN001
    """The other confirmed cards of a habit that rest on (nearly) the same notes:
    doubled before `confirm` learned `same_habit` (L-ui-modernisation-311)."""
    payload = insights._payload(row)
    if str(payload.get("rule") or "") not in ("recurrence", "streak"):
        return []
    out = []
    for other in peers:
        theirs = insights._payload(other)
        if other.id != row.id and theirs.get("rule") in ("recurrence", "streak") and insights.same_habit(theirs.get("note_ids") or [], payload.get("note_ids") or []):
            line = insights._said_now(other.text)
            told = insights._TOLD.match(line)
            out.append({"id": other.id, "sentence": told["said"] if told else line.rstrip(".")})
    return out


def merge_confirmed(session, keep, gone) -> None:  # noqa: ANN001
    """One press: `gone` (Gym) is folded into `keep` (Exercise). Its tag still
    reaches the card as an alias, and its row is a soft delete `unmerge_confirmed` undoes."""
    import json

    from tessellate.core.database import utcnow

    if keep.id == gone.id or not twins_of(keep, [gone]):
        raise ValueError("Those two do not rest on the same notes.")
    payload = insights._payload(keep)
    taken = [k for k in insights._keys(insights._payload(gone)) if k not in insights._keys(payload)]
    payload["aliases"] = [*payload.get("aliases", []), *taken]
    keep.payload = json.dumps(payload)
    gone.deleted_at = utcnow()
    session.flush()


def unmerge_confirmed(session, keep, gone) -> None:  # noqa: ANN001
    """Undo of `merge_confirmed`: the folded card is back and answers under its own tag again."""
    import json

    payload = insights._payload(keep)
    theirs = set(insights._keys(insights._payload(gone)))
    payload["aliases"] = [a for a in payload.get("aliases", []) if a not in theirs]
    keep.payload = json.dumps(payload)
    gone.deleted_at = None
    session.flush()
