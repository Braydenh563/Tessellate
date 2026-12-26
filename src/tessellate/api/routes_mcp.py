"""The tool server over streamable HTTP, and the tokens that open it (INBOX 1860).

`POST /mcp` takes one JSON-RPC message (or a list of them) and answers with
JSON, the streamable HTTP transport without its optional event stream, so
`GET /mcp` is 405 as the spec allows. The trust model, the owner's B52 ask
("a token that the user can control") as recommended in INBOX 1860:

- **A token per client**, made in Settings and shown once (`core/mcp_clients.py`
  keeps only its hash). No token, a wrong one or a revoked one is 401 before
  anything is read; it is the route's own gate, which is why `open_router` sits
  outside `require_unlock` (tests/test_every_route_is_locked.py).
- **This computer only**, unless LAN mode is on: a request from another
  device is 403 even with a good token. LAN mode is itself behind the
  password and HTTPS, and the Host and Origin checks run before this route.
- **Reads only**, unless the token was made with "Can add and change notes",
  which adds note and document writes only (`mcp_server.NOTE_WRITES`);
  deletes and the other destructive tools are never offered at all.
- **Every call is counted** on the token's row and in the app log, and a write
  is filed under the token's name in the activity panel (`execute_tool`'s agent).
"""

from __future__ import annotations

import ipaddress
import json
import logging
import os
from urllib.parse import urlsplit

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from tessellate.api import routes_auth
from tessellate.api.this_computer import this_computer_only
from tessellate.core import deps, mcp_clients, netbind, netid
from tessellate.core.deps import get_session

logger = logging.getLogger("tessellate.mcp")

open_router = APIRouter(tags=["mcp"])
router = APIRouter(tags=["mcp"])

PARSE_ERROR = -32700
#: A JSON-RPC batch past this many messages is refused whole (L-general-145:
#: 3000 calls in one POST ran 30 s and flushed the log buffer). A client
#: that needs more sends more requests, each counted on its token.
BATCH_LIMIT = 20
TOO_MANY = f"A batch holds at most {BATCH_LIMIT} messages; send the rest in another request."
NOT_HERE = "The tool server answers only on this computer. To use it from another device, turn on Other devices in Settings, Account & security."
NO_TOKEN = "This needs a tool server token from Settings, Tools it can use, sent as Authorization: Bearer, or an OAuth sign-in approved there."


#: Set by compose.yaml, which publishes the port on the host's loopback
#: only: there a request from the host arrives from the bridge's private
#: gateway address, never from loopback (docs/DOCKER.md, L-world-class-560).
PUBLISHED_ENV = "TESSELLATE_PUBLISHED_ON_LOOPBACK"


def _through_the_published_port(client) -> bool:  # noqa: ANN001  # an ASGI scope's `client`
    """In a container whose port is published on the host's loopback, a private
    (bridge) address is the host. A public one is never trusted this way."""
    if os.environ.get(PUBLISHED_ENV) != "1" or not isinstance(client, (tuple, list)) or not client:
        return False
    try:
        address = ipaddress.ip_address(str(client[0]))
    except ValueError:
        return False
    return any(address in network for network in netbind.RFC1918)


def _from_this_computer(request: Request) -> bool:
    """Both ends of the connection on loopback: the socket that accepted it
    and the address it came from (a name, as the test client sends, is read as
    local by `arrived_on_loopback`); or, in the Docker setup, the published port."""
    scope = request.scope
    if _through_the_published_port(scope.get("client")):
        return True
    if any(name in request.headers for name in netbind.FORWARDING_HEADERS):
        return False  # a tunnel's end is on loopback too; whoever it speaks for is not
    return netbind.arrived_on_loopback(scope.get("server")) and netbind.arrived_on_loopback(scope.get("client"))


def _docker_hosts_browser(request: Request) -> bool:
    """The Docker host's own browser, through the port published on its loopback: it comes from the container's
    gateway and asks for this computer by a loopback name. A device on the network keeps its own private address, or
    asks for the host's, also where somebody republished the port to the network and left `PUBLISHED_ENV` on."""
    if any(name in request.headers for name in netbind.FORWARDING_HEADERS):
        return False
    client = request.scope.get("client")
    try:
        name = urlsplit(f"//{request.headers.get('host', '')}").hostname or ""
    except ValueError:
        return False
    return netbind.is_loopback(name) and _through_the_published_port(client) and client[0] == netid.gateway()


def _this_computer_or_docker_host(request: Request) -> None:
    """`this_computer_only`, and the Docker host's own browser may make and restore a link (L-general-7805)."""
    if not _docker_hosts_browser(request):
        this_computer_only(request)


def _bearer(request: Request) -> str:
    raw = request.headers.get("authorization", "")
    scheme, _, value = raw.partition(" ")
    return value.strip() if scheme.lower() == "bearer" else ""


def _refuse(status: int, why: str, request: Request | None = None) -> JSONResponse:
    #: Where an OAuth client finds how to sign in (RFC 9728, routes_mcp_oauth.py).
    meta = f', resource_metadata="{str(request.base_url).rstrip("/")}/.well-known/oauth-protected-resource"' if request else ""
    headers = {"WWW-Authenticate": f'Bearer realm="tessellate-mcp"{meta}'} if status == 401 else None
    return JSONResponse({"jsonrpc": "2.0", "id": None, "error": {"code": -32001, "message": why}}, status_code=status, headers=headers)


def _client_for(request: Request) -> dict | JSONResponse:
    if not _from_this_computer(request) and not netbind.lan_enabled(deps.get_config()):
        return _refuse(403, NOT_HERE)
    row = mcp_clients.match(_bearer(request))
    if row is None:
        logger.info("mcp over http refused: no live token")
        return _refuse(401, NO_TOKEN, request)
    return row


def _traced(caller: dict, message: object, mcp_server) -> dict | None:  # noqa: ANN001
    """One Activity row per tool call, named for the client and the tool."""
    params = message.get("params") if isinstance(message, dict) else None
    if not (isinstance(message, dict) and message.get("method") == "tools/call" and isinstance(params, dict)):
        return mcp_server.handle_as(caller, message)
    from tessellate.core import jobruns

    title = f"{str(caller['name'])[:60]}: {str(params.get('name'))[:60].replace('_', ' ')}"
    with jobruns.job_run("mcp", title=title, origin="outside", persist=False):
        return mcp_server.handle_as(caller, message)


@open_router.post("/mcp")
async def mcp_post(request: Request) -> Response:
    from starlette.concurrency import run_in_threadpool

    from tessellate import mcp_server

    row = _client_for(request)
    if isinstance(row, JSONResponse):
        return row
    try:
        body = json.loads(await request.body() or b"null")
    except (json.JSONDecodeError, UnicodeDecodeError):
        return JSONResponse({"jsonrpc": "2.0", "id": None, "error": {"code": PARSE_ERROR, "message": "Parse error"}}, status_code=400)
    caller = {"name": row.get("name") or "mcp client", "writes": bool(row.get("writes")), "scope": row.get("scope")}
    messages = body if isinstance(body, list) else [body]
    if len(messages) > BATCH_LIMIT:
        return JSONResponse({"jsonrpc": "2.0", "id": None, "error": {"code": -32600, "message": TOO_MANY}}, status_code=413)

    def answer() -> list:
        replies = []
        for message in messages:
            if isinstance(message, dict) and "id" in message:
                logger.info("mcp over http: %s from client %s", str(message.get("method"))[:40], row["id"])
                mcp_clients.note_use(row["id"])
            reply = _traced(caller, message, mcp_server)
            if reply is not None:
                replies.append(reply)
        return replies

    replies = await run_in_threadpool(answer)
    if not replies:
        return Response(status_code=202)
    return JSONResponse(replies if isinstance(body, list) else replies[0])


@open_router.get("/mcp")
def mcp_get() -> Response:
    """No server-sent stream is offered; the spec's answer for that is 405."""
    return Response(status_code=405, headers={"Allow": "POST"})


class NewClient(BaseModel):
    name: str
    writes: bool = False
    #: `{"categories": [...], "tags": [...]}`; empty is the whole notebook (core/mcp_scope.py).
    scope: dict = {}
    #: Asked for when a password is set, like change-password (L-general-974).
    current_password: str | None = Field(default=None, max_length=1024)


@router.get("/mcp-clients")
def list_clients(response: Response, limit: int = Query(default=mcp_clients.MAX_CLIENTS, ge=1, le=mcp_clients.MAX_CLIENTS)) -> dict:
    rows = mcp_clients.listing()
    response.headers["X-Total-Count"] = str(len(rows))
    return {"clients": rows[:limit]}


@router.post("/mcp-clients", dependencies=[Depends(_this_computer_or_docker_host)])
def make_client(body: NewClient, request: Request, session: Session = Depends(get_session)) -> dict:
    name = mcp_clients.clean_name(body.name)
    if not name:
        raise HTTPException(status_code=422, detail="Give the app a name.")
    # A token outlives the session, so an unlocked screen is not enough: the
    # password, throttled and counted like an unlock (L-general-974).
    if routes_auth._get_user(session) is not None:
        routes_auth._check_current_password(request, session, body.current_password or "")
    try:
        client, token = mcp_clients.create(name, writes=body.writes, scope=body.scope)
    except mcp_clients.TooMany:
        raise HTTPException(status_code=409, detail=f"There are already {mcp_clients.MAX_CLIENTS} tokens. Revoke one first.") from None
    return {"client": client, "token": token}


@router.delete("/mcp-clients/{client_id}")
def revoke_client(client_id: str) -> dict:
    if not mcp_clients.revoke(client_id):
        raise HTTPException(status_code=404, detail="No such token.")
    return {"revoked": client_id}


@router.post("/mcp-clients/{client_id}/restore", dependencies=[Depends(_this_computer_or_docker_host)])
def restore_client(client_id: str) -> dict:
    """The Undo of Revoke (and the Redo of an undone Make a link), within the hour."""
    if not mcp_clients.restore(client_id):
        raise HTTPException(status_code=404, detail="That link can no longer come back. Make a new one.")
    return {"restored": client_id}
