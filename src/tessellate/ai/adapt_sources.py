"""The built-in sources of Adapt to me (L-world-class-2074): filing corrections, dismissed suggestions, search lessons, what it remembers, held answer style.

Each registers with `adapt.register` (see its docstring); a new source lives in its own module and does the same.
Nothing here commits: the route does. Rows about a private note are left out of every list.
"""

from __future__ import annotations

from sqlalchemy import delete, or_, select
from sqlalchemy.orm import Session

from tessellate.ai import adapt, chat_directives, learning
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


def _rows(session: Session, kinds: tuple[str, ...], *, moved: bool = False) -> list[AuditLog]:
    """Correction rows of these kinds, newest first, without the ones about a private note."""
    from tessellate.core.database import like_escape, LIKE_ESCAPE

    parts = [AuditLog.detail.like(f"{like_escape(k)}:%", escape=LIKE_ESCAPE) for k in kinds]
    if moved:
        parts.append(AuditLog.detail.like("moved from %"))
    rows = list(session.scalars(select(AuditLog).where(AuditLog.action == "correction", or_(*parts)).order_by(AuditLog.id.desc()).limit(500)))
    return learning.unsealed_rows(session, rows)


def _ids(session: Session, kinds: tuple[str, ...], *, moved: bool = False) -> list[int]:
    return [r.id for r in _rows(session, kinds, moved=moved)]


def _drop(session: Session, row_id: str, kinds: tuple[str, ...], *, moved: bool = False) -> None:
    if int(row_id) not in _ids(session, kinds, moved=moved):
        raise adapt.Unknown("That isn't something it learned.")
    session.execute(delete(AuditLog).where(AuditLog.id == int(row_id)))


def _reset_rows(session: Session, kinds: tuple[str, ...], *, moved: bool = False) -> int:
    ids = _ids(session, kinds, moved=moved)
    if ids:
        session.execute(delete(AuditLog).where(AuditLog.id.in_(ids)))
    return len(ids)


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
            out.append({"id": row.id, "text": f"{a or 'Unfiled'} to {b or 'Unfiled'}", "why": f"You moved a note out of {a or 'unfiled'} into {b or 'unfiled'}, so notes like it are filed there."})
    return out


def _filing_edit(session: Session, row_id: str, text: str) -> None:
    text = " ".join((text or "").split())[:80]
    if not text:
        raise adapt.Unsupported("A category needs a name.")
    if int(row_id) not in _ids(session, ("refile",), moved=True):
        raise adapt.Unknown("That isn't something it learned.")
    row = session.get(AuditLog, int(row_id))
    a, _ = _moved(row)
    payload = dict(learning._payload(row))
    payload.update({"kind": "refile", "from": a, "to": text})
    row.payload = payload
    row.detail = f"refile: {a} -> {text}"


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


def _dismissals_remove(session: Session, row_id: str) -> None:
    if not learning.revive_dismissals(session, {int(row_id)}):
        raise adapt.Unknown("That isn't something it learned.")


def _dismissals_reset(session: Session) -> int:
    return len(learning.revive_dismissals(session))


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
            {"id": r.id, "text": r.content + ("" if r.active else " (off)"), "why": "You wrote this." if r.source == "you" else "It saved this from a chat and you accepted it."}
            for r in _prefs(session, styled)
        ]

    return listed


def _pref_row(session: Session, row_id: str, styled: bool) -> UserPreference:
    row = next((r for r in _prefs(session, styled) if r.id == int(row_id)), None)
    if row is None:
        raise adapt.Unknown("That isn't something it learned.")
    return row


def _pref_edit(styled: bool):  # noqa: ANN202
    def edit(session: Session, row_id: str, text: str) -> None:
        from tessellate.ai.memory import MAX_PREFERENCE_CHARS

        text = (text or "").strip()
        if not text or len(text) > MAX_PREFERENCE_CHARS:
            raise adapt.Unsupported(f"Use one to {MAX_PREFERENCE_CHARS} characters.")
        _pref_row(session, row_id, styled).content = text

    return edit


def _pref_remove(styled: bool):  # noqa: ANN202
    def remove(session: Session, row_id: str) -> None:
        session.delete(_pref_row(session, row_id, styled))

    return remove


def _pref_reset(styled: bool):  # noqa: ANN202
    def reset(session: Session) -> int:
        rows = _prefs(session, styled)
        for row in rows:
            session.delete(row)
        return len(rows)

    return reset


adapt.register("filing", "Filing corrections", why="Moves you made.", list=_filing_list, edit=_filing_edit,
               remove=lambda s, i: _drop(s, i, ("refile",), moved=True), reset=lambda s: _reset_rows(s, ("refile",), moved=True), order=10)
adapt.register("dismissals", "Dismissed suggestions", why="Suggestions you said no to.", list=_dismissals_list,
               remove=_dismissals_remove, reset=_dismissals_reset, order=20)
adapt.register("boosts", "Search lessons", why="Notes you opened after a question.", list=_boosts_list,
               remove=lambda s, i: _drop(s, i, _SEARCH_KINDS), reset=lambda s: _reset_rows(s, _SEARCH_KINDS), order=30)
adapt.register("memory", "What it remembers", why="Facts and preferences you told it.", list=_pref_list(False), edit=_pref_edit(False),
               remove=_pref_remove(False), reset=_pref_reset(False), order=40)
adapt.register("style", "Answer style", why="How you asked it to answer.", list=_pref_list(True), edit=_pref_edit(True),
               remove=_pref_remove(True), reset=_pref_reset(True), order=50)
