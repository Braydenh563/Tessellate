"""Sync with another computer (WORLD_CLASS_PLAN B6): the segment it reads, pairing, and Sync now.

The other computer signs in here as an allowed LAN device of this one,
under the LAN rules unchanged (decision 4), and trades that sign-in for a
sync pass (decision 11) that `GET /sync/segment` takes in place of a
session. The work is in `entry/sync_segments.py`, `entry/sync_pull.py` and
`entry/sync_link.py`; this module only routes and gates.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from tessellate.api.routes_auth import MAX_PASSWORD_CHARS, _check_current_password, require_unlock
from tessellate.api.this_computer import is_another_device, this_computer_only
from tessellate.core import deps, lantrust, sync_state
from tessellate.core import lantrust_names
from tessellate.core.config import ConfigManager
from tessellate.core.deps import get_config, get_session
from tessellate.entry import sync_extras, sync_keys, sync_left, sync_link, sync_pull, sync_segments

router = APIRouter(tags=["sync"])
#: Registered open in `app.ROUTER_ROWS`: its own gate takes a session or a sync pass.
open_router = APIRouter(tags=["sync"])

NO_DEVICE = "Allow this computer in Other devices on the other computer first."


def require_unlock_or_pass(
    request: Request,
    config: ConfigManager = Depends(get_config),
    x_auth_token: str | None = Header(default=None),
    x_sync_pass: str | None = Header(default=None),
) -> None:
    """A signed-in session, or a pass whose device is still in Other devices.

    Remove in Other devices ends the pass with the device: the pass names
    the device it was issued to, and an unlisted device's pass is refused."""
    device = sync_state.pass_device(config.data_dir, x_sync_pass)
    if device and any(d["id"] == device for d in lantrust.devices(config.data_dir)):
        return
    require_unlock(request, config, x_auth_token)


@open_router.get("/sync/segment", dependencies=[Depends(require_unlock_or_pass)])
def sync_segment(
    since: int = Query(default=0, ge=0),
    peer: str = Query(min_length=1, max_length=40),
    reads: int = Query(default=2, ge=0),
    whole: bool = False,
    session: Session = Depends(get_session),
) -> dict:
    """This notebook's notes changed after `since`, for the computer named `peer`; `reads` is what its version knows
    (`sync_facts.CARRIES`), and one that says nothing is older. `whole`: its own notes too, when it put a backup back."""
    device = sync_state.device_id(deps.get_config().data_dir)
    return sync_segments.export_segment(session, device, since, peer, reads, whole)


@open_router.get("/sync/manifest", dependencies=[Depends(require_unlock_or_pass)])
def sync_manifest(peer: str = Query(min_length=1, max_length=40), session: Session = Depends(get_session)) -> dict:
    """One line per document, board and file with the hash of its state (decision 13)."""
    data_dir = deps.get_config().data_dir
    return sync_extras.manifest(session, data_dir, sync_state.device_id(data_dir), peer=peer)


@open_router.get("/sync/items", dependencies=[Depends(require_unlock_or_pass)])
def sync_items(
    kind: str = Query(pattern=f"^({'|'.join(sync_extras.ASKABLE)})$"),
    sid: list[str] = Query(default=[], max_length=sync_extras.MAX_ITEMS),
    peer: str = Query(min_length=1, max_length=40),
    session: Session = Depends(get_session),
) -> dict:
    """The whole state of each asked document, board, file or row."""
    data_dir = deps.get_config().data_dir
    return {"items": sync_extras.items(session, data_dir, sync_state.device_id(data_dir), kind, sid)}


@open_router.get("/sync/file", dependencies=[Depends(require_unlock_or_pass)])
def sync_file(
    sid: str = Query(min_length=3, max_length=120),
    peer: str = Query(min_length=1, max_length=40),
    session: Session = Depends(get_session),
) -> Response:
    """An attached file's bytes, or a piece of a Library file or recording, for the paired computer to keep."""
    data_dir = deps.get_config().data_dir
    found = sync_extras.file_bytes(session, data_dir, sync_state.device_id(data_dir), sid)
    if found is None:
        raise HTTPException(status_code=404, detail="That file is not here.")
    return Response(content=found[0], media_type="application/octet-stream")


def _with_left(session: Session, state: dict) -> dict:
    return {**state, "left": sync_left.line(session, state) if state["synced_at"] else ""}


@router.get("/sync/status")
def sync_status(session: Session = Depends(get_session)) -> dict:
    """Settings, Import & export, Sync: the paired computer, the last sync, its counts, what it left here and its
    failure sentence."""
    return _with_left(session, sync_pull.status(deps.get_config().data_dir))


class PassBody(BaseModel):
    peer: str = Field(min_length=1, max_length=40)
    want_key: bool = False
    #: The password again (L-world-class-929): a session is not proof of knowing it, and this hands out the
    #: data key and a pass that outlives the session, so it is checked and throttled like `/auth/recovery-key`.
    password: str = Field(min_length=1, max_length=MAX_PASSWORD_CHARS)


@router.post("/sync/pass")
def sync_pass(body: PassBody, request: Request, session: Session = Depends(get_session)) -> dict:
    """The other computer, signed in, asks for its pass (decision 11).

    It must carry a device cookie and the password. A device from the network that had to wait
    for Allow is listed already; one that did not have to (asking off, or
    this computer itself) is listed now, so Remove can always end the pass."""
    data_dir = deps.get_config().data_dir
    _check_current_password(request, session, body.password)
    if body.want_key and request.headers.get("sec-fetch-site"):
        #: Decision 12, enforced: a browser always sends `Sec-Fetch-*` (a page's script cannot drop it),
        #: Tessellate's own pairing client sends none. The key is for a paired notebook, never a browser tab.
        raise HTTPException(status_code=403, detail="The data key is only given to another Tessellate notebook, not to a browser.")
    raw = request.cookies.get(lantrust.DEVICE_COOKIE, "")
    if not 20 <= len(raw) <= 100:
        raise HTTPException(status_code=403, detail=NO_DEVICE)
    if body.peer == sync_state.device_id(data_dir):  # a copy of this notebook's folder: its notes are these
        raise HTTPException(status_code=403, detail=sync_segments.SAME_ID)
    must_wait = is_another_device(request) and lantrust.load(data_dir)["ask_new_devices"]
    if must_wait and not lantrust.device_known(data_dir, raw):
        raise HTTPException(status_code=403, detail=NO_DEVICE)
    address = request.client.host if request.client else ""
    name = f"Paired notebook, {lantrust_names.device_name(request.headers.get('user-agent'))}"
    device = lantrust.remember_device(data_dir, raw, name, address)
    answer = {"pass": sync_state.issue_pass(data_dir, device), "device": sync_state.device_id(data_dir)}
    if body.want_key:
        # Decision 12: only a Tessellate peer asks; a phone browser signed in over the LAN never gets
        # the data key. A copy of it cannot be revoked without re-keying, so Remove does not take it back.
        answer["key"] = sync_keys.own_key_for_peer()
    return answer


class PairBody(BaseModel):
    address: str = Field(min_length=3, max_length=200)
    password: str = Field(min_length=1, max_length=1024)


@router.post("/sync/pair", dependencies=[Depends(this_computer_only)])
def sync_pair(body: PairBody) -> dict:
    """Pair with the computer at `address`, signing in with its password (decision 10).

    From this computer only: it makes this computer connect somewhere."""
    data_dir = deps.get_config().data_dir
    try:
        sync_link.pair(data_dir, body.address, body.password)
    except sync_link.PairError:
        return {**sync_pull.status(data_dir), "error": sync_link.last_problem()}
    return {**sync_pull.status(data_dir), "error": ""}


@router.delete("/sync/pair", dependencies=[Depends(this_computer_only)])
def sync_unpair() -> dict:
    """Forget the paired computer here; Remove it in Other devices there to end its pass."""
    data_dir = deps.get_config().data_dir
    sync_state.forget_link(data_dir)
    return sync_pull.status(data_dir)


@router.post("/sync/now")
def sync_now(session: Session = Depends(get_session)) -> dict:
    """Pull the paired computer's changes into this notebook."""
    data_dir = deps.get_config().data_dir
    if not sync_pull.RUNNING.acquire(blocking=False):
        return {**sync_pull.status(data_dir), "error": sync_pull.BUSY}
    try:
        return _with_left(session, sync_pull.pull(session, data_dir))
    finally:
        sync_pull.RUNNING.release()


@router.post("/sync/reset", dependencies=[Depends(this_computer_only)])
def sync_reset() -> dict:
    """A new sync id for this notebook (Settings, Sync): the cure for a notebook folder copied to a second computer.

    From this computer only, like pairing, and not while a sync runs. Other computers pair again."""
    data_dir = deps.get_config().data_dir
    if not sync_pull.RUNNING.acquire(blocking=False):
        raise HTTPException(status_code=409, detail=sync_pull.BUSY)
    try:
        device = sync_state.reset_device(data_dir)
    finally:
        sync_pull.RUNNING.release()
    return {**sync_pull.status(data_dir), "device": device, "error": ""}
