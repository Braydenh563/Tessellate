"""`/mcp-servers`: the outside MCP servers the agent may use (L-chat-2033; `ai/mcp_tools.py` holds the rules).

Changing the list starts or names a program, so every route is for this computer only.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, Field

from tessellate.ai import mcp_tools
from tessellate.ai.tools._common import ToolError
from tessellate.api.this_computer import runs_on_this_computer, this_computer_only
from tessellate.core import egress

router = APIRouter(prefix="/mcp-servers", tags=["mcp"], dependencies=[Depends(this_computer_only)])


class NewServer(BaseModel):
    name: str = Field(max_length=40)
    command: str = Field(max_length=400)


class Enabled(BaseModel):
    tools: list[str] = Field(default_factory=list, max_length=60)


def _wrap(call):
    try:
        return call()
    except ToolError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("")
def list_servers() -> dict:
    return {"servers": [mcp_tools.public(row) for row in mcp_tools.load()], "offline_lock": egress.offline_lock()}


@router.post("", dependencies=[Depends(runs_on_this_computer)])
def add_server(body: NewServer) -> dict:
    return _wrap(lambda: mcp_tools.public(mcp_tools.add(body.name, body.command)))


@router.delete("/{name}")
def remove_server(name: str) -> dict:
    _wrap(lambda: mcp_tools.remove(name))
    return {"ok": True}


@router.post("/{name}/refresh", dependencies=[Depends(runs_on_this_computer)])
async def refresh_server(name: str) -> dict:
    return await run_in_threadpool(lambda: _wrap(lambda: mcp_tools.public(mcp_tools.refresh(name))))


@router.put("/{name}/tools")
def switch_tools(name: str, body: Enabled) -> dict:
    return _wrap(lambda: mcp_tools.public(mcp_tools.set_enabled(name, body.tools)))
