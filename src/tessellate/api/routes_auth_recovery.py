"""The sign-in routes for the vault key and recovery: rotate the vault key, make and save a recovery key, recover and reset.

Moved out of `routes_auth.py` whole (L-world-class-914, a pure move); the routes keep their paths (`routes_auth.router` includes this module's router, whose paths take the `/auth` prefix there). Names tests patch on `routes_auth` are read through it (`_base`).
"""

from __future__ import annotations

import logging
import os
import sys
from pathlib import Path
from fastapi import APIRouter, Depends, Header, HTTPException, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from tessellate.core import (
    crypto,
    desktop_dialog,
    hellostore,
    password_reset,
    reset_code,
    pinstore,
    sealed_rekey,
    sync_state,
    vault,
)
from tessellate.core.config import ConfigManager
from tessellate.core.deps import get_config, get_session
from tessellate.entry import manager_private
from tessellate.api.this_computer import this_computer_only
from tessellate.repo import auth as auth_repo
from tessellate.api import routes_auth as _base  # patched on the original by tests: read late
from tessellate.api.routes_auth import (
    MAX_PASSWORD_CHARS,
    PasswordBody,
    _clear_unlock_failures,
    _client_key,
    _from_this_computer,
    _get_user,
    _grant_media,
    _hash_password,
    _iso,
    _issue_token,
    _media_tickets,
    _new_password_problem,
    _owner_seen,
    _password_matches,
    _refuse_if_throttled,
    _revoke_media,
    _unlock_failed,
    _unlock_succeeded,
    end_every_session,
    password_warning,
    require_unlock,
)

router = APIRouter(prefix="/auth", tags=["auth"])


class RotateVaultKeyBody(BaseModel):
    current_password: str = Field(min_length=1, max_length=MAX_PASSWORD_CHARS)


def _reencrypted(entries: list, old_key: bytes, new_key: bytes) -> tuple[list, int]:
    """(entry, plaintext, new ciphertext) for each note the old key opens, each
    checked under the new key, and the count left as it was (see the route)."""
    rewritten = []
    sealed = 0
    for entry in entries:
        try:
            plaintext = crypto.decrypt(old_key, entry.content)
        except crypto.DecryptionError:
            sealed += 1
            continue
        rewritten.append((entry, plaintext, crypto.encrypt(new_key, plaintext)))

    # Verify the round trip against the REAL ciphertext just produced, not a
    # throwaway marker, before any of it becomes the only copy on disk.
    for entry, plaintext, new_ciphertext in rewritten:
        if crypto.decrypt(new_key, new_ciphertext) != plaintext:
            raise HTTPException(
                status_code=500,
                detail="The re-encrypted notes did not check out, so nothing was changed.",
            )
    return rewritten, sealed


@router.post("/rotate-vault-key", dependencies=[Depends(require_unlock)])
def rotate_vault_key(
    body: RotateVaultKeyBody,
    request: Request,
    response: Response,
    session: Session = Depends(get_session),
    x_auth_token: str | None = Header(default=None),
) -> dict:
    """Re-key the vault: a fresh DEK, with every private note moved onto it.

    `/change-password` deliberately does NOT do this, see crypto.py's own
    design note. It only re-wraps the DEK (32 bytes); the DEK ITSELF never
    changes, on purpose, so an ordinary password change can't touch a single
    note. That is the right trade for that endpoint, but it leaves exactly
    one long-lived secret in this app that nothing ever rotates: the key
    that actually encrypts every private note. If an old wrapped-DEK ever
    got out: a stolen backup made before a password change, a copied
    database file: it still opens *today's* notes, because they are still
    under the very same DEK the backup was wrapped around. This endpoint is
    the fix for that: generate a new DEK and move every note onto it, so an
    old exposure stops mattering.

    All-or-nothing, deliberately paranoid (this is the HIGH RISK direction
    CLAUDE.md calls out for this exact feature): every note is decrypted
    with the OLD key and re-encrypted with the NEW one entirely in memory
    first; nothing is written to the database, and the in-memory key is not
    swapped, until every note round-trips cleanly under the new key AND the
    vault row's re-wrap succeeds: all inside the one commit below. A
    DecryptionError, a crash, or any other exception before that commit
    leaves the OLD key and OLD ciphertext exactly as they were; there is no
    step where a note is only half-migrated.
    """
    user = _get_user(session)
    if user is None:
        raise HTTPException(status_code=400, detail="No password is set yet. Set one up first.")
    # SEC-04 (audit 2026-10-05): the unlock throttle, or a session that never
    # gave the password (sign-in off) could guess it here at bcrypt speed.
    client = _client_key(request)
    _refuse_if_throttled(client)
    if not _password_matches(body.current_password, user.password_hash):
        _unlock_failed(client)
        raise HTTPException(status_code=401, detail="That isn't your current password.")
    _unlock_succeeded(client)

    if not vault.exists(session):
        raise HTTPException(status_code=400, detail="There are no private notes to re-encrypt yet.")
    if vault.key() is None:
        vault.open_with(session, body.current_password)  # see change-password
        vault.grant(x_auth_token)
    old_key = vault.key()
    if old_key is None:
        raise HTTPException(
            status_code=409,
            detail="Unlock the app before rotating the encryption key.",
        )

    # "all": every note in every workspace, deleted or not, a note this
    # misses would be left encrypted under the OLD key forever, because the
    # vault row (and therefore the only wrapped copy of that key) is about to
    # point at the NEW one instead.
    session.info["workspace_id"] = "all"
    private_entries = [
        entry
        for entry in auth_repo.every_entry(session)
        if crypto.is_encrypted(entry.content)
    ]

    new_key = crypto.new_dek()

    # Decrypt with the OLD key and re-encrypt with the NEW one, entirely in
    # memory, before a single ORM object is touched.
    #
    # **A note the current key cannot open is left exactly as it is** (INBOX
    # 663). Until the reset was a button on the lock screen this raised, and
    # a notebook reset without its recovery key could never re-key again: its
    # sealed private notes were made under the vault the reset removed, so
    # the current key opens none of them, and one was enough for a 500
    # (measured on the forgotpw.js data dir, 2026-10-06). Leaving such a note
    # is safe in the one direction this guard exists for: it is unreadable by
    # the current key before the re-key and after it, so nothing that could
    # be read becomes unreadable. Its ciphertext is not touched, so its own
    # old key (in an old backup's vault row) still opens it.
    rewritten, sealed = _reencrypted(private_entries, old_key, new_key)

    for entry, _plaintext, new_ciphertext in rewritten:
        entry.content = new_ciphertext
    manager_private.rekey_private_extras(session, old_key, new_key)

    vault_row = auth_repo.vault(session)
    new_salt = crypto.new_salt()
    vault_row.kdf_salt = new_salt
    vault_row.wrapped_dek = crypto.wrap_dek(new_key, body.current_password, new_salt)
    # The recovery key wraps the OLD key, and the old key is exactly what a
    # re-key exists to make worthless (INBOX 663). So a notebook that had one
    # is handed its successor, wrapping the new key, in the same commit; the
    # old one is dead from here. One without a key stays without.
    recovery_key = vault.issue_recovery(session, new_key) if vault_row.recovery_wrapped_dek else None

    _base.log_action(
        session, "edited", "vault",
        detail=f"encryption key rotated ({len(rewritten)} note(s) re-encrypted)",
    )
    # L-general-850: the sealed files follow after the commit, from a marker
    # written first, so a rotation cut off anywhere is finished, never lost.
    data_dir = get_config().data_dir
    if not sealed_rekey.begin(data_dir, old_key, new_key):
        # An earlier rotation's files could not all be moved yet (a full disk):
        # a new key now would leave some under a key nothing keeps.
        raise HTTPException(
            status_code=409,
            detail="Some private files are still moving to the last key. Free some disk space and try again.",
        )
    session.commit()  # one transaction: every note and the vault row, or none

    # Only now, after the commit that made it real, does memory follow, with
    # every sealed file's lock held, and the files move onto the new key.
    files_left = sealed_rekey.carry(data_dir, old_key, new_key, swap=lambda: vault.set_key(new_key))
    # The PIN wraps the old key, which is what a re-key exists to retire.
    pinstore.forget(get_config().data_dir)
    hellostore.forget(get_config().data_dir)  # bound the same way as the PIN

    # Same reasoning as change-password: rotating a key you suspect is
    # compromised should not leave anything already open still trusted on
    # the old one.
    _base._active_tokens.pop(x_auth_token or "", None)
    ended = len(_base._active_tokens)
    _base._active_tokens.clear()
    _media_tickets.clear()
    vault.revoke_all()
    sync_state.revoke_passes(get_config().data_dir)  # L-world-class-929: a pass is a session too
    token = _issue_token(request)
    vault.grant(token)
    _grant_media(request, response, token)
    return {
        "rotated": True,
        "notes_reencrypted": len(rewritten),
        "notes_sealed": sealed,
        "files_left": files_left,
        "token": token,
        "other_sessions_ended": ended,
        "recovery_key": recovery_key,
    }


RESET_WORD = "RESET"


_RECOVERY_KEY_MAX_CHARS = 200  # a key is 39 with its dashes; room for spaces


class RecoveryKeyBody(BaseModel):
    current_password: str = Field(min_length=1, max_length=MAX_PASSWORD_CHARS)


class RecoverBody(BaseModel):
    recovery_key: str = Field(min_length=1, max_length=_RECOVERY_KEY_MAX_CHARS)
    new_password: str = Field(min_length=1, max_length=MAX_PASSWORD_CHARS)


class ResetBody(BaseModel):
    confirm: str = Field(default="", max_length=32)
    #: The six digits the server printed to its terminal (INBOX 1424).
    code: str = Field(default="", max_length=16)


def _refuse_unless_this_computer(request: Request) -> None:
    if not _from_this_computer(request):
        raise HTTPException(
            status_code=403,
            detail="Reset your password on the computer this notebook lives on.",
        )


def _end_sessions_and_issue(request: Request, response: Response) -> str:
    """Every session, every vault grant and every sync pass ends; the caller gets a new one."""
    _base._active_tokens.clear()
    _media_tickets.clear()
    vault.revoke_all()
    sync_state.revoke_passes(get_config().data_dir)
    token = _issue_token(request)
    vault.grant(token)
    _grant_media(request, response, token)
    return token


@router.post("/recovery-key", dependencies=[Depends(require_unlock)])
def make_recovery_key(
    body: RecoveryKeyBody,
    request: Request,
    session: Session = Depends(get_session),
    x_auth_token: str | None = Header(default=None),
) -> dict:
    """Make a recovery key, or replace the one there is. Shown once.

    The current password, checked and throttled like an unlock, for the
    reason `/auth/change-password` gives: an unlocked screen is not proof of
    knowing it, and this hands out a second way into private notes.
    """
    user = _get_user(session)
    if user is None:
        raise HTTPException(status_code=400, detail="No password is set yet. Set one up first.")
    client = _client_key(request)
    _refuse_if_throttled(client)
    if not _password_matches(body.current_password, user.password_hash):
        _unlock_failed(client)
        raise HTTPException(status_code=401, detail="That isn't your current password.")
    _unlock_succeeded(client)
    if vault.key() is None:
        # A session without the password (sign-in off): the one just checked
        # opens the vault for it, as change-password does.
        vault.open_with(session, body.current_password)
        vault.grant(x_auth_token)
    recovery_key = vault.issue_recovery(session, vault.key())
    if recovery_key is None:
        raise HTTPException(status_code=409, detail="Unlock the app before making a recovery key.")
    _base.log_action(session, "edited", "vault", detail="recovery key made")
    session.commit()
    return {
        "recovery_key": recovery_key,
        "recovery_key_created_at": _iso(vault.recovery_created_at(session)),
    }


class SaveRecoveryKeyBody(BaseModel):
    #: The text of the .txt the page built: the key and a few lines on what it
    #: is for. Short by construction; the cap only bounds a stray request.
    text: str = Field(min_length=1, max_length=4000)


RECOVERY_KEY_FILE = "tessellate-recovery-key.txt"


@router.post("/recovery-key/save", dependencies=[Depends(require_unlock), Depends(this_computer_only)])
def save_recovery_key(body: SaveRecoveryKeyBody, config: ConfigManager = Depends(get_config)) -> dict:
    """Download .txt in the desktop window: a native Save dialog (INBOX 671).

    Never `/files/save`, whose exports folder sits inside the data dir: a key
    beside the notebook opens its private notes for whoever copies the folder.
    The dialog starts in Documents, and a place inside the data dir is refused
    even when chosen by hand. A browser tab never comes here; it downloads.
    The text is written and forgotten: not logged, not in the audit trail.
    """
    if os.getenv("TESSELLATE_DESKTOP") != "1":
        raise HTTPException(status_code=409, detail="Only the desktop app shows a Save dialog.")

    chosen = desktop_dialog.save_dialog(RECOVERY_KEY_FILE, desktop_dialog.documents_folder())
    if chosen is None:
        return {"saved": False}
    target = chosen.expanduser().resolve()
    notebook = Path(config.data_dir).expanduser().resolve()
    if target == notebook or notebook in target.parents:
        raise HTTPException(
            status_code=400,
            detail="Save it outside the notebook's own folder, or anyone who copies the folder gets the key.",
        )
    try:
        target.write_text(body.text, encoding="utf-8")
    except OSError:
        raise HTTPException(status_code=400, detail="Couldn't save there. Choose another folder.") from None
    return {"saved": True, "path": str(target)}


@router.post("/recover")
def recover(
    body: RecoverBody,
    request: Request,
    response: Response,
    session: Session = Depends(get_session),
) -> dict:
    """"I have my recovery key": a new password, private notes kept.

    In this order, each step refusing before anything is written: this
    computer, the wait a run of wrong guesses has earned, the new password's
    own rules (a 400 that says nothing about the key), the key's shape (a 400
    that says nothing about the notebook), then the key itself. On success,
    in one commit: the DEK the key unwrapped is wrapped by the new password,
    the hash changes, and a new recovery key replaces the used one. Then
    every session and vault grant ends, and the caller is handed a new one.
    """
    _refuse_unless_this_computer(request)
    client = _client_key(request)
    _refuse_if_throttled(client, "recovery keys")
    user = _get_user(session)
    if user is None:
        raise HTTPException(status_code=400, detail="No password is set yet. Set one up first.")
    problem = _new_password_problem(body.new_password)
    if problem:
        raise HTTPException(status_code=400, detail=problem)
    if crypto.normalise_recovery_key(body.recovery_key) is None:
        raise HTTPException(
            status_code=400,
            detail="A recovery key is 32 letters and digits in eight groups of four. Check it and try again.",
        )
    dek = vault.open_with_recovery(session, body.recovery_key)
    if dek is None:
        _unlock_failed(client)
        raise HTTPException(status_code=401, detail="That recovery key is wrong.")
    _unlock_succeeded(client)
    vault.rewrap_with(session, dek, body.new_password)
    user.password_hash = _hash_password(body.new_password)
    # Spent: its wrap is overwritten by the successor's in this commit.
    new_key = vault.issue_recovery(session, dek)
    _base.log_action(session, "edited", "user", user.id, "password reset with the recovery key")
    session.commit()
    vault.set_key(dek)  # only after the commit, as `rotate_vault_key` does
    pinstore.forget(get_config().data_dir)  # bound to the old password hash
    hellostore.forget(get_config().data_dir)  # bound the same way as the PIN
    _owner_seen.clear()
    token = _end_sessions_and_issue(request, response)
    return {
        "token": token,
        "vault_open": True,
        "recovery_key": new_key,
        "warning": password_warning(body.new_password),
    }


@router.post("/reset-code")
def request_reset_code(request: Request, session: Session = Depends(get_session)) -> dict:
    """Print a six-digit reset code on the server's terminal (INBOX 1424).

    This computer only, like the reset itself. The answer says how long the
    code lasts and nothing else: the code is never in a response or the log
    buffer. Asking again replaces the live code, and wrong tries are counted
    by the login throttle, so asking again does not buy more guesses.
    """
    _refuse_unless_this_computer(request)
    if _get_user(session) is None:
        raise HTTPException(status_code=400, detail="No password is set yet. Set one up first.")
    try:
        expires_in = reset_code.issue()
    except reset_code.TooSoon as soon:
        raise HTTPException(
            status_code=429,
            detail=f"A code was just printed. Look for it, or ask again in {soon.retry_after} seconds.",
            headers={"Retry-After": str(soon.retry_after)},
        ) from None
    if reset_code.stderr_is_terminal():
        return {"expires_in": expires_in, "where": "terminal"}
    return {"expires_in": expires_in, "where": "log", "log_file": _stderr_log_name()}


def _stderr_log_name() -> str:
    """The file name (never the path) the code went to when there is no terminal."""
    name = Path(str(getattr(sys.stderr, "name", ""))).name
    if name.endswith(".log"):
        return name
    # A shell redirect (`2> server.log`) leaves the stream named "<stderr>"; the descriptor knows the file.
    try:
        name = Path(os.readlink("/proc/self/fd/2")).name
    except OSError:
        name = ""
    if name.endswith(".log"):
        return name
    from tessellate.core import maintenance

    logs = sorted(maintenance.logs_dir(get_config().data_dir).glob("launcher-*.log"), key=lambda f: f.stat().st_mtime)
    return logs[-1].name if logs else "desktop-stdio.log"


@router.post("/reset-code/open-logs")
def open_reset_code_logs(request: Request) -> dict:
    """Open the logs folder for the lock card when the code went to a log file.

    This computer only, the same guard as the code. It opens a file manager
    window and answers `ok` and nothing else, so no path leaks to a locked page.
    """
    _refuse_unless_this_computer(request)
    from tessellate.api.routes_files import reveal_folder
    from tessellate.core import maintenance

    folder = maintenance.logs_dir(get_config().data_dir)
    try:
        reveal_folder(folder, "the launcher logs")
    except HTTPException:
        # reveal_folder's detail names the path; a locked page gets a fixed line.
        logging.getLogger("tessellate.auth").warning("couldn't open the launcher logs at %s", folder)
        #: 503, not 500: no file manager here is the environment, not a fault
        #: of the server (audit 1030 Y13).
        raise HTTPException(
            status_code=503, detail="Couldn't open the logs folder. Look in the logs folder inside your data folder."
        ) from None
    return {"ok": True}


@router.post("/reset")
def reset(
    body: ResetBody,
    request: Request,
    response: Response,
    session: Session = Depends(get_session),
    config: ConfigManager = Depends(get_config),
) -> dict:
    """"I don't have it": the terminal's `--reset-password`, from the card.

    `core.password_reset.reset_password` does the work for both doors, so the
    notebook they leave is the same. Then every session ends here, the key
    in memory is forgotten, and the app goes to first-run setup.
    """
    _refuse_unless_this_computer(request)
    if body.confirm.strip() != RESET_WORD:
        raise HTTPException(status_code=400, detail="Type RESET to confirm.")
    if _get_user(session) is None:
        raise HTTPException(status_code=400, detail="No password is set yet. Set one up first.")
    # The code is the credential (INBOX 1424): read from the server's own
    # terminal, so a local program that can only send requests cannot reset.
    # A wrong one earns the same waits as a wrong password.
    client = _client_key(request)
    _refuse_if_throttled(client, "reset codes")
    if not reset_code.check(body.code):
        _unlock_failed(client)
        raise HTTPException(
            status_code=401,
            detail="That code is wrong or has run out. Ask for a new one.",
        )
    _unlock_succeeded(client)
    password_reset.reset_password(session, config)
    end_every_session()
    _revoke_media(request, response)
    _clear_unlock_failures()
    return {"reset": True}


@router.post("/password-check")
def password_check(body: PasswordBody) -> dict:
    """What setup will say about this password, before it is chosen
    (L-ui-modernisation-417: the weak-password warning came after the write,
    in a toast). Stateless: it rates a string and keeps nothing."""
    return {"problem": _new_password_problem(body.password), "warning": password_warning(body.password)}
