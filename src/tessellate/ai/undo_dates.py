"""An Undo puts back what the act changed beside the thing asked for: when each thing it touched was last changed
(written back where nothing has touched it since), and no category the act made is left behind, empty."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from tessellate.core.database import Attachment, Bookmark, Category, Document, Entry, Filed, MediaUpload, Recording

#: Carried on the last Undo step, so an Undo is still one step for each thing done.
KEY = "_put_back"
_MODELS = {"note": Entry, "document": Document, "bookmark": Bookmark, "media": MediaUpload, "attachment": Attachment, "recording": Recording}
_COLUMNS = ("updated_at", "edited_at", "user_filed")


def _columns(model) -> list[str]:  # noqa: ANN001
    return [c for c in _COLUMNS if c in model.__table__.columns]


def _dates(session: Session, kind: str, ids=None) -> dict[int, list]:  # noqa: ANN001
    """{row id: [its dates, as text]} for the rows of a kind, all of them or those of `ids`."""
    model = _MODELS[kind]
    query = select(model.id, *(getattr(model, c) for c in _columns(model)))
    if ids is not None:
        query = query.where(model.id.in_(ids))
    return {row[0]: [v.isoformat() if isinstance(v, datetime) else v for v in row[1:]] for row in session.execute(query)}


def _due(session: Session, carried: list[dict]) -> list[tuple[str, int, list]]:
    """What an Undo's dates write: the rows still as the act left them. Read before the Undo touches them."""
    due: list[tuple[str, int, list]] = []
    for extra in carried:
        for kind, rows in (extra.get("rows") or {}).items():
            if kind not in _MODELS or not _columns(_MODELS[kind]):
                continue
            now = _dates(session, kind, [int(i) for i in rows])
            due += [(kind, int(i), was) for i, (was, left) in rows.items() if now.get(int(i)) == left]
    return due


def before(session: Session, steps: list[dict]) -> dict:
    """What `after` needs: every dated row as it is now, and what this run is to put back. Takes `KEY` off the steps."""
    carried = [(step.get("arguments") or {}).pop(KEY) for step in steps if KEY in (step.get("arguments") or {})]
    made = [i for extra in carried for i in extra.get("categories") or []]
    dates = {kind: _dates(session, kind) for kind, model in _MODELS.items() if _columns(model)}
    return {"dates": dates, "due": _due(session, carried), "made": made, "categories": set(session.scalars(select(Category.id)))}


def _drop_empty(session: Session, ids: list) -> None:
    for category in session.scalars(select(Category).where(Category.id.in_([int(i) for i in ids]))):
        holders = (Entry, *Filed.__subclasses__())
        if not any(session.scalar(select(m.id).where(m.category_id == category.id).limit(1)) for m in holders):
            session.delete(category)
    session.commit()


def _write(session: Session, due: list[tuple[str, int, list]]) -> None:
    for kind, row_id, was in due:
        model = _MODELS[kind]
        values = {c: datetime.fromisoformat(v) if c != "user_filed" and v else v for c, v in zip(_columns(model), was, strict=False)}
        #: A plain UPDATE: through the ORM, `updated_at`'s own `onupdate` would move it again.
        session.execute(update(model.__table__).where(model.__table__.c.id == row_id).values(**values))
    if due:
        session.commit()
        session.expire_all()


def _moved(session: Session, dates: dict) -> dict:
    """{kind: {row id: [its dates before, its dates now]}} for the rows the run moved."""
    moved = {}
    for kind, old in dates.items():
        now = _dates(session, kind)
        if rows := {str(i): [was, now[i]] for i, was in old.items() if i in now and now[i] != was}:
            moved[kind] = rows
    return moved


def after(session: Session, held: dict, undo: list[dict]) -> None:
    """Write the dates this run puts back, and put on the last of `undo` what puts back the ones it moved."""
    _write(session, held["due"])
    if held["made"]:
        _drop_empty(session, held["made"])
    if not undo:
        return
    moved, made = _moved(session, held["dates"]), sorted(set(session.scalars(select(Category.id))) - held["categories"])
    if moved or made:
        undo[-1] = {**undo[-1], "arguments": {**(undo[-1].get("arguments") or {}), KEY: {"rows": moved, "categories": made}}}
