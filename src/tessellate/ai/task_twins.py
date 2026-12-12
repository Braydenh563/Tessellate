"""Two small readers the task acts share: a reminder and a checklist line of one name (L-chat-501),
and a moment as one aware UTC time (L-chat-502)."""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy.orm import Session


def twins(session: Session, parsed: dict, title) -> list[dict] | None:  # noqa: ANN001
    """A reminder and a checklist line with the same name, when that is what the name met (L-chat-501)."""
    from tessellate.ai.task_acts import _candidates, _stems

    wanted = _stems(str(parsed.get("about") or ""))
    same = [i for i in _candidates(session, parsed.get("kind"), title, done=parsed.get("intent") == "uncomplete") if wanted and i["stems"] == wanted]
    return same if len({i["kind"] for i in same}) > 1 else None


def told_apart(twins: list[dict], head: str, tail: str) -> dict:
    """The question that names the two kinds, with a button for each, so the name is not asked for again."""
    name = twins[0]["text"]
    kinds = {"reminder": "reminder", "checklist": "checklist item"}
    said = {"reminder": "the reminder", "checklist": f"the checklist line {twins[0]['where']}"}
    asks = [f"{head.lower() if head != 'Mark' else 'mark'} the {kinds[k]} {name}{f' {tail}' if tail else ''}" for k in dict.fromkeys(i["kind"] for i in twins)]
    return {"line": f"“{name}” is both a reminder and a checklist line {twins[-1]['where']}. Which one do you mean: {' or '.join(said[k] for k in dict.fromkeys(i['kind'] for i in twins))}?", "asks": asks}


def utc_iso(moment: datetime, utc: bool = False) -> str:
    """`moment` as one aware UTC time. A naive one is the person's own clock, or UTC when it is a stored value (`utc`)."""
    if moment.tzinfo is None:
        if utc:
            moment = moment.replace(tzinfo=timezone.utc)
        else:
            from tessellate.core import deps
            from tessellate.core.config import user_now

            moment = moment.replace(tzinfo=user_now(deps.get_config()).tzinfo)
    return moment.astimezone(timezone.utc).isoformat()
