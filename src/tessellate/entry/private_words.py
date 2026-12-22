"""**The server alone says whose words these are.** A source note is looked up across every space and the bin; an id
that cannot be found, or one below zero (a note that cannot be named), counts as private. Words are matched against
private notes, private documents and their earlier versions, those the key in hand can read. A shut private space's words are never consulted, so no
answer says whether something is in one (its ids read like ids that do not exist)."""

from __future__ import annotations

import re

from sqlalchemy import bindparam, text
from sqlalchemy.orm import Session

from tessellate.core import crypto, vault
from tessellate.core.database import PackedText

#: (kind, row id) -> (stored value, what to look for): decrypted once while the vault is open.
_CACHE: dict[tuple[str, int], tuple[object, tuple]] = {}
vault.ended_hooks.append(lambda _tokens: _CACHE.clear())

_MARK = re.compile(r"^\s*(?:(?:[-*+>]|\d+[.)]|#{1,6}|\[[ xX]?\])\s*)+")
#: Words in a row that two texts share only when one was taken from the other.
_RUN = 5

_PRIVATE = "(t.is_private = 1 OR t.workspace_id IN :spaces)"
_ROWS = {
    "note": f"SELECT t.id, t.content, t.workspace_id FROM entries t WHERE {_PRIVATE}",
    "note-version": f"SELECT r.id, r.content, t.workspace_id FROM entry_revisions r JOIN entries t ON t.id = r.entry_id WHERE {_PRIVATE}",
    "document": f"SELECT t.id, t.content, t.workspace_id FROM documents t WHERE {_PRIVATE}",
    "document-version": f"SELECT r.id, r.content, t.workspace_id FROM document_revisions r JOIN documents t ON t.id = r.document_id WHERE {_PRIVATE}",
}


def _private_spaces(session: Session) -> set[str]:
    return set(session.connection().execute(text("SELECT id FROM spaces WHERE is_private = 1")).scalars())


def _shut(session: Session) -> set[str]:
    return set(session.info.get("sealed_workspaces") or ())


def _note_rows(session: Session, ids: set[int]) -> dict[int, tuple[int, str]]:
    """`id -> (is_private, space)`, whatever space the request is in and whether or not it is binned."""
    query = text("SELECT id, is_private, workspace_id FROM entries WHERE id IN :ids").bindparams(bindparam("ids", expanding=True))
    return {row[0]: (row[1], row[2]) for row in session.connection().execute(query, {"ids": sorted(ids)})}


def private_source(session: Session, ids) -> bool:  # noqa: ANN001  # any iterable of ids, None skipped
    """Whether any of these source notes is, or may be, private."""
    wanted = {i for i in ids if i is not None}
    if not wanted:
        return False
    rows = _note_rows(session, wanted)
    hidden = _private_spaces(session)
    return any(i not in rows or rows[i][0] or rows[i][1] in hidden for i in wanted)


def _flat(part: str) -> str:
    return " ".join(re.findall(r"\w+", part.lower()))


def _runs(words: list[str]) -> set[str]:
    return {" ".join(words[i : i + _RUN]) for i in range(len(words) - _RUN + 1)}


def _lines(raw: str) -> list[str]:
    return [flat for flat in (_flat(_MARK.sub("", line)) for line in raw.splitlines()) if flat]


def _prepare(content: str) -> tuple:
    """What gives a text away. Headings are left out (two notes share one) unless it has nothing else."""
    body = "\n".join(line for line in content.splitlines() if not line.lstrip().startswith("#")).strip() or content
    lines = _lines(body)
    whole = " ".join(lines)
    sentences = {f for f in (_flat(part) for part in re.split(r"[.!?\n]+", body)) if len(f.split()) >= 4 and len(f) >= 16}
    return _runs(whole.split()), sentences, {line for line in lines if len(line) >= 8}, whole


def _holds(mine: tuple, draft: tuple) -> bool:
    runs, sentences, lines, whole = mine
    there_runs, there_lines, there = draft
    if runs & there_runs or len(lines & there_lines) >= 2 or any(f" {s} " in there for s in sentences):
        return True
    if len(whole.split()) >= _RUN or len(whole) < 4:
        return False
    #: A note too short for a run of words: all of it, as a line of its own or as a phrase.
    return whole in there_lines or (" " in whole and len(whole) >= 6 and f" {whole} " in there)


def _sources(session: Session, spaces_only: bool):  # noqa: ANN202
    """What to look for, a row at a time; None for one the key cannot open."""
    hidden = _private_spaces(session)
    shut = _shut(session)
    key = vault.key()
    fresh: dict[tuple[str, int], tuple[object, tuple]] = {}
    for kind, sql in _ROWS.items():
        query = text(sql).bindparams(bindparam("spaces", expanding=True))
        for row_id, stored, space in session.connection().execute(query, {"spaces": sorted(hidden)}):
            if space in shut or (spaces_only and space not in hidden):
                continue
            held = _CACHE.get((kind, row_id))
            if held is None or held[0] != stored:
                plain = PackedText().process_result_value(stored, None) or ""
                if crypto.is_encrypted(plain):
                    #: With no key, words cannot be compared, and calling every text private would refuse every save
                    #: made while locked: the source ids are still checked (`private_source`).
                    if key is None:
                        continue
                    try:
                        plain = crypto.decrypt(key, plain)
                    except crypto.DecryptionError:
                        yield None
                        continue
                held = (stored, _prepare(plain))
            if key is not None:
                fresh[(kind, row_id)] = held
            yield held[1]
    if not spaces_only:
        _CACHE.clear()
    _CACHE.update(fresh)


def holds_private(session: Session, words: str, *, spaces_only: bool = False) -> bool:
    """Whether `words` hold private words (`spaces_only`: a private space's). One the key cannot open may."""
    lines = _lines(words)
    whole = " ".join(lines)
    draft = (_runs(whole.split()), set(lines), f" {whole} ")
    if not whole:
        return False
    found = [mine is None or _holds(mine, draft) for mine in _sources(session, spaces_only)]
    return any(found)


def any_private(session: Session) -> bool:
    """Whether the notebook holds anything private at all."""
    query = "SELECT EXISTS(SELECT 1 FROM spaces WHERE is_private = 1) OR EXISTS(SELECT 1 FROM entries WHERE is_private = 1) OR EXISTS(SELECT 1 FROM documents WHERE is_private = 1)"
    return bool(session.connection().execute(text(query)).scalar())


def made_from_private(session: Session, ids, words: str | None = None) -> bool:  # noqa: ANN001
    """Whether something new made from these notes, or from these words at the writing desk, has to be private."""
    return private_source(session, ids) or (words is not None and holds_private(session, words))


def _desk_parts(desk: dict) -> tuple[set[int], str]:
    """The note ids a desk's draft names, and all its words."""
    rows = [one for key in ("versions", "sources") for one in desk.get(key) or [] if isinstance(one, dict)]
    ids = {i for i in (desk.get("noteId"), desk.get("fromNote"), *(one.get("id") for one in rows)) if isinstance(i, int)}
    words = [desk.get("thoughts"), desk.get("draft"), *(one.get("text") for one in rows)]
    return ids, "\n".join(w for w in words if isinstance(w, str))


def desk_is_private(session: Session, desk: dict) -> bool:
    """Whether a desk's draft has to stay sealed."""
    return made_from_private(session, *_desk_parts(desk))


def desk_in_private_space(session: Session, desk: dict) -> bool:
    """Whether a desk's draft came from a private space. Asked only while the spaces are open."""
    ids, words = _desk_parts(desk)
    hidden = _private_spaces(session)
    if not hidden:
        return False
    if ids and any(space in hidden for _private, space in _note_rows(session, ids).values()):
        return True
    return holds_private(session, words, spaces_only=True)
