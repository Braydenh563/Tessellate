"""L-chat-357: a silent wait on the model is reported every few seconds."""

from __future__ import annotations

import asyncio
import json
import threading
import time

from tessellate.api.chat_agent import stop_when_gone


def _slow(seconds: float):
    yield '{"type": "meta"}\n'
    time.sleep(seconds)
    yield '{"type": "done"}\n'


async def _collect(heartbeat: float, seconds: float) -> list[dict]:
    out = []
    async for line in stop_when_gone(threading.Event(), _slow(seconds), heartbeat=heartbeat):
        out.append(json.loads(line))
    return out


def test_a_slow_step_emits_waiting_beats():
    events = asyncio.run(_collect(0.1, 0.45))
    beats = [e for e in events if e["type"] == "waiting"]
    assert len(beats) >= 3 and beats[0]["seconds"] == 0
    assert [e["type"] for e in events if e["type"] != "waiting"] == ["meta", "done"]


def test_no_heartbeat_by_default():
    assert all(e["type"] != "waiting" for e in asyncio.run(_collect(0.0, 0.2)))
