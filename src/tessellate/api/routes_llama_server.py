"""`/models/llama-server`: download and run llama.cpp's server on this computer (L-chat-873; `ai/llama_server.py`)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, Field

from tessellate.ai import llama_server
from tessellate.api.this_computer import runs_on_this_computer, this_computer_only

router = APIRouter(prefix="/models/llama-server", tags=["models"], dependencies=[Depends(this_computer_only)])


class Start(BaseModel):
    model_path: str = Field(max_length=1000)


async def _run(call, *args):
    try:
        return await run_in_threadpool(call, *args)
    except llama_server.EngineError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


class Release(BaseModel):
    url: str = Field(max_length=2000)
    sha256: str = Field(max_length=80)


@router.put("/release", dependencies=[Depends(runs_on_this_computer)])
async def release(body: Release) -> dict:
    return await _run(llama_server.set_release, body.url, body.sha256)


@router.get("")
def status() -> dict:
    return llama_server.status()


@router.post("/download", dependencies=[Depends(runs_on_this_computer)])
async def download() -> dict:
    return await _run(llama_server.download)


@router.post("/start", dependencies=[Depends(runs_on_this_computer)])
async def start(body: Start) -> dict:
    return await _run(llama_server.start, body.model_path)


@router.post("/stop", dependencies=[Depends(runs_on_this_computer)])
async def stop() -> dict:
    return await _run(llama_server.stop)


@router.delete("", dependencies=[Depends(runs_on_this_computer)])
async def remove() -> dict:
    return await _run(llama_server.remove)
