"""The built-in sources of Adapt to me (L-world-class-2074): filing corrections, dismissed suggestions, search lessons, what it remembers, held answer style.

Each registers with `adapt.register` (see its docstring); a new source lives in its own module and does the same.
Nothing here commits: the route does. Rows about a private note are left out of every list.
"""

from __future__ import annotations

import importlib

from sqlalchemy import delete, or_, select
from sqlalchemy.orm import Session

from tessellate.ai import adapt, adapt_capture, adapt_writing, chat_directives, learning
from tessellate.core import deps
from tessellate.core.config import user_now
from tessellate.core.database import UserPreference
from tessellate.core.database_models_more import AuditLog

_SEARCH_KINDS = ("open_after_ask", "wrong_answer")
_DISMISS_WORDS = {
    "dismiss_link": "a suggested link",
    "dismiss_merge": "a suggested merge",
    "dismiss_link_type": "a suggested link type",
    "dismiss_tension": "a flagged contradiction",
    "dismiss_resurface": "a resurfaced note",
    "dismiss_insight": "an insight",
}


def _snap(row) -> dict:  # noqa: ANN001
    """A row's column values, to put it back exactly (its id included)."""
    return {c.key: getattr(row, c.key) for c in row.__mapper__.column_attrs}


def _put_back(model, snaps: list[dict]):  # noqa: ANN001, ANN202
    def undo(session: Session) -> None:
        for snap in snaps:
            if session.get(model, snap["id"]) is None:
                session.add(model(**snap))

    return undo


def _rows(session: Session, kinds: tuple[str, ...], *, moved: bool = False) -> list[AuditLog]:
    """Correction rows of these kinds, newest first, without the ones about a private note."""
    from tessellate.core.database import LIKE_ESCAPE, like_escape

    parts = [AuditLog.detail.like(f"{like_escape(k)}:%", escape=LIKE_ESCAPE) for k in kinds]
    if moved:
        parts.append(AuditLog.detail.like("moved from %"))
    rows = list(session.scalars(select(AuditLog).where(AuditLog.action == "correction", or_(*parts)).order_by(AuditLog.id.desc()).limit(500)))
    return learning.unsealed_rows(session, rows)


def _ids(session: Session, kinds: tuple[str, ...], *, moved: bool = False) -> list[int]:
    return [r.id for r in _rows(session, kinds, moved=moved)]


def _drop(session: Session, row_id: str, kinds: tuple[str, ...], *, moved: bool = False):  # noqa: ANN202
    if int(row_id) not in _ids(session, kinds, moved=moved):
        raise adapt.Unknown("That isn't something it learned.")
    row = session.get(AuditLog, int(row_id))
    snap = _snap(row)
    session.delete(row)
    return _put_back(AuditLog, [snap])


def _reset_rows(session: Session, kinds: tuple[str, ...], *, moved: bool = False):  # noqa: ANN202
    ids = _ids(session, kinds, moved=moved)
    snaps = [_snap(r) for r in session.scalars(select(AuditLog).where(AuditLog.id.in_(ids)))] if ids else []
    if ids:
        session.execute(delete(AuditLog).where(AuditLog.id.in_(ids)))
    return len(ids), _put_back(AuditLog, snaps)


# --- filing -------------------------------------------------------------------------


def _moved(row: AuditLog) -> tuple[str, str]:
    payload = learning._payload(row)
    if payload.get("from") or payload.get("to"):
        return str(payload.get("from") or ""), str(payload.get("to") or "")
    words = str(row.detail or "")
    if words.startswith("moved from ") and " to " in words:
        a, _, b = words[len("moved from "):].partition(" to ")
        return a.strip(), b.strip()
    return "", ""


def _filing_list(session: Session) -> list[dict]:
    out = []
    for row in _rows(session, ("refile",), moved=True):
        a, b = _moved(row)
        if a or b:
            why = f"You moved a note out of {a or 'unfiled'} into {b or 'unfiled'}, so notes like it are filed there."
            if learning._payload(row).get("set"):
                why = f"You changed where these go: notes like it are filed in {b or 'unfiled'}."
            out.append({"id": row.id, "text": f"{a or 'Unfiled'} to {b or 'Unfiled'}", "why": why})
    return out


def _filing_edit(session: Session, row_id: str, text: str):  # noqa: ANN202
    text = " ".join((text or "").split())[:80]
    if not text:
        raise adapt.Unsupported("A category needs a name.")
    if int(row_id) not in _ids(session, ("refile",), moved=True):
        raise adapt.Unknown("That isn't something it learned.")
    row = session.get(AuditLog, int(row_id))
    a, _ = _moved(row)
    old_payload, old_detail = row.payload, row.detail
    payload = dict(learning._payload(row))
    payload.update({"kind": "refile", "from": a, "to": text, "set": True})
    row.payload = payload
    row.detail = f"refile: {a} -> {text}"

    def undo(session: Session) -> None:
        back = session.get(AuditLog, int(row_id))
        if back is not None:
            back.payload, back.detail = old_payload, old_detail

    return undo


# --- dismissals ---------------------------------------------------------------------


def _dismissals_list(session: Session) -> list[dict]:
    out = []
    rows = learning.unsealed_rows(session, [r for r in _all_dismissal_rows(session)])
    for row in rows:
        kind = str(learning._payload(row).get("kind") or "")
        what = _DISMISS_WORDS.get(kind, kind.replace("dismiss_", "").replace("_", " "))
        out.append({"id": row.id, "text": f"Hidden: {what}", "why": f"You dismissed {what}, so it is not offered again. Remove to offer it again."})
    return out


def _all_dismissal_rows(session: Session) -> list[AuditLog]:
    live = {rid for rid, _, _ in learning.live_dismissals(session, True)}
    return [r for r in session.scalars(select(AuditLog).where(AuditLog.id.in_(live)).order_by(AuditLog.id.desc()))] if live else []


def _dismissals_remove(session: Session, row_id: str):  # noqa: ANN202
    ids = learning.revive_dismissals(session, {int(row_id)})
    if not ids:
        raise adapt.Unknown("That isn't something it learned.")
    return lambda s: learning.restore_dismissals(s, ids)


def _dismissals_reset(session: Session):  # noqa: ANN202
    ids = learning.revive_dismissals(session)
    return len(ids), lambda s: learning.restore_dismissals(s, ids)


# --- search lessons -----------------------------------------------------------------


def _boosts_list(session: Session) -> list[dict]:
    out = []
    for row in _rows(session, _SEARCH_KINDS):
        subject = learning._payload(row).get("subject") or {}
        q = str(subject.get("question") or "").strip()
        if q:
            out.append({"id": row.id, "text": f"\u201c{q[:80]}\u201d", "why": "You opened a note after asking this, so it ranks higher for the same question."})
    return out


# --- what it remembers, and held answer style ---------------------------------------


def _prefs(session: Session, styled: bool) -> list[UserPreference]:
    rows = session.scalars(select(UserPreference).where(UserPreference.proposed == False).order_by(UserPreference.id.desc()))  # noqa: E712
    return [r for r in rows if bool(chat_directives.targets(str(r.content or ""))) is styled]


def _pref_list(styled: bool):  # noqa: ANN202
    def listed(session: Session) -> list[dict]:
        return [
            {"id": r.id, "text": r.content + ("" if r.active else " (off)"), "why": ("You added this." if styled else "You wrote this.") if r.source == "you" else "It saved this from a chat and you accepted it."}
            | (adapt_writing.ways(r.content) if styled else {})
            for r in _prefs(session, styled)
        ]

    return listed


def _pref_row(session: Session, row_id: str, styled: bool) -> UserPreference:
    row = next((r for r in _prefs(session, styled) if r.id == int(row_id)), None)
    if row is None:
        raise adapt.Unknown("That isn't something it learned.")
    return row


def _reword(row: UserPreference, content: str):  # noqa: ANN202
    """The person's own change: the words are theirs now, and its Undo puts both back."""
    row_id, old, source = row.id, row.content, row.source
    row.content, row.source = content, "you"

    def undo(session: Session) -> None:
        back = session.get(UserPreference, row_id)
        if back is not None:
            back.content, back.source = old, source

    return undo


def _pref_edit(styled: bool):  # noqa: ANN202
    def edit(session: Session, row_id: str, text: str):  # noqa: ANN202
        from tessellate.ai.memory import MAX_PREFERENCE_CHARS

        text = (text or "").strip()
        if not text or len(text) > MAX_PREFERENCE_CHARS:
            raise adapt.Unsupported(f"Use one to {MAX_PREFERENCE_CHARS} characters.")
        return _reword(_pref_row(session, row_id, styled), text)

    return edit


def _pref_remove(styled: bool):  # noqa: ANN202
    def remove(session: Session, row_id: str):  # noqa: ANN202
        row = _pref_row(session, row_id, styled)
        snap = _snap(row)
        session.delete(row)
        return _put_back(UserPreference, [snap])

    return remove


def _pref_reset(styled: bool):  # noqa: ANN202
    def reset(session: Session):  # noqa: ANN202
        rows = _prefs(session, styled)
        snaps = [_snap(r) for r in rows]
        for row in rows:
            session.delete(row)
        return len(rows), _put_back(UserPreference, snaps)

    return reset


# --- capture defaults -----------------------------------------------------------------


def _where():  # noqa: ANN202
    config = deps.get_config()
    return config.data_dir, user_now(config)


def capture_guess() -> list[dict]:
    """A new note's chips: its likely category, and tags it may be given, each with why (L-general-2322). The route
    drops the ones that no longer hold (`entry/capture.known_guesses`, the rule the save applies too)."""
    if adapt.ignoring():
        return []
    out = []
    for row in adapt_capture.list_items(*_where()):
        kind, _, value = row["id"].partition(":")
        label, press = (value, "add it") if kind == "tag" else (f"Category: {value}", "take it off")
        out.append({"id": row["id"], "label": label, "why": f"{row['why']} Press to {press}."})
    return out


def capture_removed(item_id: str):  # noqa: ANN201
    """Count a chip taken off; hands back the undo (None while off)."""
    if adapt.ignoring():
        return None
    kind, _, value = item_id.partition(":")
    return _capture_change(lambda d, now: adapt_capture.record_removed(d, kind, value, now))


def _capture_list(session: Session) -> list[dict]:
    data_dir, now = _where()
    rows = adapt_capture.list_items(data_dir, now)
    #: By name: the entry layer imports back into `ai` (cycle lint). The same filter the chips pass.
    known = set(importlib.import_module("tessellate.entry.capture").known_guesses(session, [r["id"] for r in rows]))
    return [{"id": r["id"], "text": f"{r['label']}: {r['value']}", "why": r["why"]} for r in rows if r["id"] in known]


def _capture_change(change) -> object:  # noqa: ANN001
    """Run `change(data_dir, now)` and hand back the undo."""
    data_dir, now = _where()
    return adapt_capture.undoable(data_dir, lambda: change(data_dir, now))


def _capture_has(session: Session, item_id: str) -> None:
    if item_id not in {r["id"] for r in _capture_list(session)}:
        raise adapt.Unknown("That isn't something it learned.")


def _capture_edit(session: Session, item_id: str, text: str):  # noqa: ANN202
    text = " ".join((text or "").split())[:80]
    if not text:
        raise adapt.Unsupported("A default needs a name.")
    _capture_has(session, item_id)
    return _capture_change(lambda d, now: adapt_capture.edit(d, item_id, text, now))


def _capture_remove(session: Session, item_id: str):  # noqa: ANN202
    _capture_has(session, item_id)
    return _capture_change(lambda d, now: adapt_capture.remove(d, item_id, now))


def _capture_reset(session: Session):  # noqa: ANN202
    count = len(_capture_list(session))
    return count, _capture_change(lambda d, now: adapt_capture.reset(d))


adapt.register("capture", "New note defaults", why="Learned from the notes you filed.", list=_capture_list, edit=_capture_edit,
               remove=_capture_remove, reset=_capture_reset, order=15)
adapt.register("filing", "Filing corrections", why="Moves you made.", list=_filing_list, edit=_filing_edit,
               remove=lambda s, i: _drop(s, i, ("refile",), moved=True), reset=lambda s: _reset_rows(s, ("refile",), moved=True), order=10)
adapt.register("dismissals", "Dismissed suggestions", why="Suggestions you said no to.", list=_dismissals_list,
               remove=_dismissals_remove, reset=_dismissals_reset, order=20)
adapt.register("boosts", "Search lessons", why="Notes you opened after a question.", list=_boosts_list,
               remove=lambda s, i: _drop(s, i, _SEARCH_KINDS), reset=lambda s: _reset_rows(s, _SEARCH_KINDS), order=30)
adapt.register("memory", "What it remembers", why="Facts and preferences you told it.", list=_pref_list(False), edit=_pref_edit(False),
               remove=_pref_remove(False), reset=_pref_reset(False), order=40)
def _style_rows(session: Session, keys: set[str]) -> list[UserPreference]:
    return [r for r in _prefs(session, True) if keys & set(chat_directives.targets(str(r.content or "")))]


def _style_add(session: Session, key: str):  # noqa: ANN202
    spec = adapt_writing.spec(key)
    old = _style_rows(session, {spec.key, *spec.opposite.split()})
    snaps = [_snap(r) for r in old]
    for row in old:
        session.delete(row)
    new = UserPreference(content=spec.keep, source="you")
    session.add(new)
    session.flush()
    new_id = new.id

    def undo(session: Session) -> None:
        back = session.get(UserPreference, new_id)
        if back is not None:
            session.delete(back)
            session.flush()
        _put_back(UserPreference, snaps)(session)

    return undo


def _style_adjust(session: Session, row_id: str, step: int):  # noqa: ANN202
    row = _pref_row(session, row_id, True)
    return _reword(row, adapt_writing.spec(adapt_writing.next_key(row.content, step)).keep)


adapt.register("style", "Answer style", why="How you asked it to answer.", list=_pref_list(True), edit=_pref_edit(True),
               remove=_pref_remove(True), reset=_pref_reset(True), order=2, group="writing",
               add=_style_add, adjust=_style_adjust, choices=adapt_writing.CHOICES)
