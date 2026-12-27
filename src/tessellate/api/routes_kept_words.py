"""The words typed but not yet saved, kept sealed across a lock (INBOX 1747, row 22).

Locking empties every field the person was typing in (`purgeLockedContent`,
app.js). Rather than lose a half-written note, the page hands the typed fields
here just before it locks: they are sealed with the vault key into one file in
the data folder and handed back after the next unlock. While locked the file is
ciphertext and this router answers 401 like every other, so the words are no
more readable than a private note.

One file, for every tab. A lock adds its set (`add`): two tabs that idle out in one
moment both seal here, and the second wrote over the first one's words. The newest is
`fields`, the ones before it wait in `more`, and the unlock that hands them back clears
all of them. Nothing here is a note; it never reaches search or the graph.

**`held`** is the other half: the draft of a private note or document while it
is being edited. The browser keeps such a draft so a reload loses nothing, and
kept it in its own storage in plain text (audit 1222, a2). It keeps the id
there now and the words here, one key at a time, until the edit is saved or
dropped. A lock's set of fields, and the unlock that hands it back, leave
`held` alone. A draft of something in a private space is handed back only while
the private spaces are open.

**`file-key`** is for the bytes that wait in the browser: a picture or file put
into a note, message or board that is not saved yet (`held-files.js`). They are
too big for this file and may be a private note's, so the page seals them where
they rest with the key given here and keeps the key in memory only: a lock, a
crash or a closed browser leaves ciphertext. The key is made from the vault
key, never the vault key itself, and a private space's files have one of their
own, given only while the private spaces are open.
"""

from __future__ import annotations

import json
import os
import secrets
import threading
import time

from fastapi import APIRouter, Depends, Header, HTTPException, Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from tessellate.core import browser_keys, crypto, spacelock, sync_state, vault
from tessellate.core.atomic_io import loads_stored
from tessellate.core.config import ConfigManager
from tessellate.core.database import impersonate_workspace
from tessellate.core.deps import get_config, get_session
from tessellate.entry import private_files, private_space, private_words
from tessellate.repo import content

router = APIRouter(prefix="/kept-words", tags=["kept-words"])

FILE = browser_keys.KEPT_WORDS
#: Field count and total text kept: a lock must never be a way to fill the disk.
MAX_FIELDS = 80
MAX_CHARS = 400_000
#: A draft held while two tabs type: each call reads the file, changes its part and writes it back.
_LOCK = threading.Lock()


class KeptWordsIn(BaseModel):
    fields: dict[str, str] | None = Field(default=None, max_length=MAX_FIELDS)
    #: A lock's set, beside the ones still waiting; without it `fields` and `more` are all there is.
    add: bool = False
    more: list[dict[str, str]] = Field(default_factory=list, max_length=MAX_FIELDS)
    #: Drafts to hold, by "note:12", "document:7" or "document:new" (an empty value lets one go). Given alone, the typed fields stay as they are.
    held: dict[str, str] = Field(default_factory=dict, max_length=MAX_FIELDS)
    #: Drafts a browser kept while the app was away: one typed since, in another window or on another device, stays.
    again: bool = False


def _path(config: ConfigManager):  # noqa: ANN202
    return config.data_dir / FILE


def _load(config: ConfigManager, dek: bytes) -> dict:
    """The file's contents, or none. An unreadable file (another key) reads as none."""
    try:
        data = loads_stored(crypto.decrypt(dek, _path(config).read_text(encoding="utf-8")))
    except (crypto.DecryptionError, ValueError, OSError):
        data = {}
    return {"fields": data.get("fields", {}), "more": data.get("more", []), "held": data.get("held", {}), "at": data.get("at")}


#: Marks a set a lock took in a private space: its words go back while the private spaces are open, and the page
#: puts them in a private space alone (vault-unlock.js `mayShow`).
BEHIND = "@space"


def _waiting(now: dict) -> list[dict[str, str]]:
    return [one for one in (now["fields"], *now["more"]) if one]


def _behind(now: dict, token: str | None) -> list[dict[str, str]]:
    """The sets that are not handed back while the private spaces are shut: not the page's to let go."""
    return [] if spacelock.opened(token) else [one for one in _waiting(now) if BEHIND in one]


def _sets(now: dict, body: KeptWordsIn) -> list[dict[str, str]]:
    """Every set of typed fields to keep, newest first, none of them twice."""
    waiting = _waiting(now)
    given = [] if body.fields is None else [body.fields, *body.more]
    found: list[dict[str, str]] = []
    for one in [*given, *(waiting if body.add or body.fields is None else [])]:
        kept = {key[:80]: text for key, text in one.items() if text}
        if kept and kept not in found:
            found.append(kept)
    return found


def _store(config: ConfigManager, dek: bytes, sets: list[dict[str, str]], held: dict[str, dict]) -> None:
    path = _path(config)
    if not sets and not held:
        path.unlink(missing_ok=True)
        return
    sealed = crypto.encrypt(dek, json.dumps({"fields": sets[0] if sets else {}, "more": sets[1:], "held": held, "at": time.time()}))
    tmp = path.with_suffix(".tmp")
    tmp.write_text(sealed, encoding="utf-8")
    os.replace(tmp, path)


def _refuse_over(texts: list[str]) -> None:
    if sum(map(len, texts)) > MAX_CHARS or len(texts) > MAX_FIELDS:
        raise HTTPException(status_code=413, detail="Too much typed text to keep.")


def _in_private_space(session: Session, key: str) -> bool:
    """Whether the thing this draft is of sits behind the private spaces' own lock. One that
    cannot be read counts as inside: a shut space hides its rows from every query."""
    kind, _, number = key.partition(":")
    if kind not in ("note", "document") or not number.isdigit():
        return private_space.is_private_space(session, session.info.get("workspace_id"))
    with impersonate_workspace(session, ""):
        row = content.KINDS[kind].find_any(session, int(number))
    return row is None or private_space.is_private_space(session, row.workspace_id)


@router.put("")
def keep(
    body: KeptWordsIn,
    session: Session = Depends(get_session),
    config: ConfigManager = Depends(get_config),
    x_auth_token: str | None = Header(default=None),
) -> dict:
    """Seal the typed fields, or hold a private draft. 409 when there is no key to seal
    with (sign-in off: nothing is private then, and the page keeps the words where they are)."""
    dek = vault.key()
    if dek is None:
        return _unsealed(session, body)
    with _LOCK:
        now = _load(config, dek)
        if body.fields and body.add and private_space.is_private_space(session, session.info.get("workspace_id")):
            body.fields[BEHIND] = "1"
        sets = _sets(now, body)
        sets += [one for one in _behind(now, x_auth_token) if one not in sets]
        held = now["held"]
        desk = _hold(session, held, body, x_auth_token)
        _refuse_over([text for one in sets for text in one.values()])
        #: The desk's drafts have a cap of their own, so they never crowd out an unsaved edit.
        for desks in (True, False):
            _refuse_over([one["text"] for key, one in held.items() if key.startswith("desk:") is desks])
        _store(config, dek, sets, held)
    return {"kept": len(sets[0]) if sets else 0, **({"desk": desk} if desk else {})}


def _unsealed(session: Session, body: KeptWordsIn) -> dict:
    """With no key: a desk that names and quotes nothing private needs no seal, and the page may keep it itself."""
    if "desk:draft" in body.held:
        said = _shut_desk(session, body.held["desk:draft"])
        if said != private_words.PRIVATE:
            return {"kept": 0, "desk": {"held": False, said: True}}
    raise HTTPException(status_code=409, detail="Unlock first.")


def _hold(session: Session, held: dict, body: KeptWordsIn, token: str | None) -> dict | None:
    """Take the drafts given into `held`; the answer of the writing desk's, when it is among them."""
    desk = None
    for key, text in body.held.items():
        if key == "desk:draft":
            desk = _hold_desk(session, held, text, token)
            continue
        if body.again and _typed_at(held.get(key[:80], {}).get("text", "")) > _typed_at(text):
            continue
        held.pop(key[:80], None)
        if text:
            held[key[:80]] = {"text": text, "space": _in_private_space(session, key)}
    return desk


def _typed_at(text: str) -> float:
    """When the page says a draft was typed (`at`, its own clock); 0 for one that does not say."""
    try:
        return float(json.loads(text)["at"])
    except (ValueError, TypeError, KeyError):
        return 0.0


def _shut_desk(session: Session, text: str) -> str:
    """What may become of a draft there is no key to seal: `plain`, `unchecked` or private."""
    try:
        desk = json.loads(text)
        if "clear" in desk or not private_words.any_private(session):
            return private_words.PLAIN
        return private_words.judge_desk(session, desk)
    except (ValueError, TypeError, AttributeError):
        return private_words.PRIVATE


def _hold_desk(session: Session, held: dict, text: str, token: str | None) -> dict:
    """Keep the writing desk's draft. Nothing is written over: a draft another window changed since this one read
    it keeps its own slot. The answer says only where this one went, never what it is made from."""
    try:
        desk = json.loads(text)
        if "clear" in desk:
            for slot, rev in desk["clear"]:
                old = held.get(f"desk:{slot}")
                if old and json.loads(old["text"]).get("rev") == rev:
                    del held[f"desk:{slot}"]
            return {"held": True}
        slot = str(desk.get("id") or "")[:40]
    except (ValueError, TypeError, AttributeError):
        raise HTTPException(status_code=422, detail="Not a writing desk draft.") from None
    #: Judged while the key is open, so that it is still known to be private once it is not.
    private_words.judge_desk(session, desk)
    old = held.get(f"desk:{slot}") if slot else None
    forked = bool(old) and json.loads(old["text"]).get("rev") != desk.get("base")
    if forked or not slot:
        slot = secrets.token_hex(8)
    rev = secrets.token_hex(8)
    #: Sticky: a draft that once held a private space's words stays behind that space's lock. A shut space is not
    #: consulted (nothing on this screen came from it since it was shut). `space`: the page says it was written in one.
    space = bool((old and old["space"]) or desk.get("space")) or (
        spacelock.opened(token) and private_words.desk_in_private_space(session, desk)
    )
    held[f"desk:{slot}"] = {"text": json.dumps({**desk, "id": slot, "rev": rev, "at": time.time()}), "space": space}
    return {"held": True, "id": slot, "rev": rev, "forked": forked}


@router.get("")
def read(config: ConfigManager = Depends(get_config), x_auth_token: str | None = Header(default=None)) -> dict:
    """The kept fields and the held drafts, or none."""
    dek = vault.key()
    if dek is None:
        return {"fields": {}, "more": [], "held": {}, "at": None}
    data = _load(config, dek)
    shut = not spacelock.opened(x_auth_token)
    first, *more = [one for one in _waiting(data) if not (shut and BEHIND in one)] or [{}]
    return {**data, "fields": first, "more": more, "held": {key: one["text"] for key, one in data["held"].items() if not (shut and one["space"])}}


@router.get("/private-source")
def private_source(url: str, session: Session = Depends(get_session)) -> dict:
    """Whether the picture or file at `url` is private, asked before its words are added to a note."""
    return {"is_private": private_files.is_private_source(session, url)}


def erase(config: ConfigManager) -> None:
    """Everything was deleted, held drafts and typed words with it."""
    with _LOCK:
        _path(config).unlink(missing_ok=True)


@router.delete("", status_code=204)
def forget(config: ConfigManager = Depends(get_config), x_auth_token: str | None = Header(default=None)) -> Response:
    """The typed fields are back in the page. A held draft stays until its edit is saved or dropped."""
    dek = vault.key()
    with _LOCK:
        if dek is None:
            _path(config).unlink(missing_ok=True)
        else:
            now = _load(config, dek)
            _store(config, dek, _behind(now, x_auth_token), now["held"])
    return Response(status_code=204)


@router.get("/file-key")
def file_key(
    session: Session = Depends(get_session),
    config: ConfigManager = Depends(get_config),
    x_auth_token: str | None = Header(default=None),
) -> dict:
    """The keys the page seals waiting files with, and which one the open space `use`s. `needed` is
    False only where there is no vault, so nothing can be private; with one shut, no key is given.
    `older`: the ones from before the vault was given a new key, to open what was sealed with them."""
    dek = vault.key()
    #: With sign-in off what waits is not sealed, so nothing else says which notebook it is of (two can share an address).
    notebook = sync_state.device_id(config.data_dir)
    if dek is None:
        return {"needed": vault.exists(session), "use": None, "vault": None, "space": None, "notebook": notebook}
    inside = private_space.is_private_space(session, session.info.get("workspace_id"))
    shut = not spacelock.opened(x_auth_token)
    older = [{**one, "space": None if shut else one["space"]} for one in browser_keys.older(config.data_dir, dek)]
    return {
        "needed": True,
        "notebook": notebook,
        "use": "space" if inside else "vault",
        "vault": browser_keys.made_from(dek, "vault"),
        "space": None if shut else browser_keys.made_from(dek, "space"),
        **({"older": older} if older else {}),
    }
