"""A phone on the network never makes this computer act (the owner,
2026-10-11: "I pressed open file location for the support bundle on my phone
and it opened up file explorer on my computer which is cool but worried me a
bit. I need maximum trust, proper safe connection, proper security for the
lan and open connection")."""

from __future__ import annotations

import importlib
import pkgutil

import pytest
from fastapi import APIRouter, HTTPException
from starlette.requests import Request

import tessellate.api
from tessellate.api.this_computer import is_another_device, this_computer_only

#: Every act kept for this computer, by what it does: `this_computer_only` for one that changes the notebook or its
#: settings, `runs_on_this_computer` for one that runs or ends a program, or opens a file or a window (the Docker host's
#: browser is refused those, L-general-9202). A guarded route in neither list, or in the wrong one, fails.
HOST_ONLY = {
    "DELETE /audit",
    "POST /auth/hello/enrol/begin",
    "POST /auth/hello/enrol/finish",
    "POST /auth/hello/forget",
    "POST /auth/lan-certificate",
    "POST /auth/pin",
    "POST /auth/pin/forget",
    "POST /backups/bring-back",  # as a restore (L-general-4644)
    "POST /backups/bundle/restore",
    "GET /backups/inside",
    "POST /backups/replace",
    "POST /backups/restore",  # the copies are the way back from what a phone did (w-security-1222)
    "PUT /backups/retention",
    "DELETE /backups/{name:path}",
    "DELETE /embedding-models/legacy/{item_id}",
    "POST /embedding-models/pull",
    "POST /embedding-models/use",
    "DELETE /embedding-models/{model_id}",
    "POST /embedding-models/{model_id}/download",
    "GET /extras/{extra_id}/newer",
    "POST /files/save",
    "POST /import/directory",
    "DELETE /logs",  # a phone must not erase the record of its own sign-in (audit B11)
    "DELETE /logs/lag",
    "POST /mcp-clients",  # a long-lived token (L-general-640)
    "POST /mcp-clients/{client_id}/restore",
    "GET /mcp-servers",
    "DELETE /mcp-servers/{name}",
    "PUT /mcp-servers/{name}/tools",
    "POST /models/bench",  # model-heavy, like a pull (L-chat-817)
    "POST /models/bench/stop",
    "GET /models/blind/prompts",
    "GET /models/blind/round",
    "POST /models/blind/round/{token}/vote",
    "GET /models/blind/tally",
    "POST /models/blind/votes",
    "DELETE /models/blind/votes/{vote_id}",
    "POST /models/delete",
    "POST /models/embedding-backend",
    "PUT /models/hf-token",
    "POST /models/hf-token/swap",
    "GET /models/llama-server",
    "POST /models/provider",
    "POST /models/pull",
    "POST /notebook/erase",
    "GET /reminders/feed",
    "POST /reminders/feed",  # a lasting address anyone can read (L-general-7806)
    "GET /running-copies",
    "POST /shutdown",
    "POST /sync/folder",  # a path on this computer's disk (CodeQL path injection review)
    "DELETE /sync/pair",
    "POST /sync/pair",
    "POST /sync/reset",
    "GET /system/doctor",
    "GET /system/maintenance",
    "POST /system/restart",
    "DELETE /voice/models/{size}",
    "POST /websearch/detect-searxng",
}
RUNS = {
    "POST /auth/recovery-key/save",  # a save dialog
    "POST /desktop/fullscreen",
    "POST /desktop/print",
    "POST /desktop/print/pdf",
    "POST /extras/bulk",
    "POST /extras/{extra_id}/bundled",
    "POST /extras/{extra_id}/install",
    "POST /extras/{extra_id}/newer",
    "POST /extras/{extra_id}/uninstall",
    "POST /files/open-exports-folder",  # opens a window
    "POST /mcp-servers",  # a command Atlas starts later
    "POST /mcp-servers/{name}/refresh",
    "DELETE /models/llama-server",
    "POST /models/llama-server/download",
    "POST /models/llama-server/start",
    "POST /models/llama-server/stop",
    "PUT /models/llama-server/release",
    "POST /running-copies/{pid}/shutdown",
    "POST /system/console-mode",
    "POST /system/desktop-shortcut",
    "POST /system/open-logs-folder",
    "POST /system/open-notification-settings",
    "POST /system/reinstall-on-start",
    "POST /system/start-with-computer",
    "POST /update/apply",
    "POST /websearch/searxng/reinstall",
    "POST /websearch/searxng/start",
    "POST /websearch/searxng/stop",
}


def _request(client: str, headers: dict[str, str] | None = None) -> Request:
    raw = [(k.lower().encode(), v.encode()) for k, v in (headers or {}).items()]
    return Request({"type": "http", "method": "POST", "path": "/", "headers": raw, "client": (client, 50000)})


@pytest.mark.parametrize("client", ["192.168.0.50", "10.1.2.3", "2001:db8::5", "fe80::1%en0", "100.64.0.9"])
def test_another_device_is_refused(client):
    with pytest.raises(HTTPException) as caught:
        this_computer_only(_request(client))
    assert caught.value.status_code == 403 and "Not available on this device" in caught.value.detail


@pytest.mark.parametrize("client", ["127.0.0.1", "::1", "::ffff:127.0.0.1"])
def test_this_computer_is_let_through(client):
    assert this_computer_only(_request(client)) is None


def test_a_tunnel_on_this_computer_is_another_device():
    assert is_another_device(_request("127.0.0.1", {"X-Forwarded-For": "203.0.113.9"}))


def _guarded(guard: str) -> set[str]:
    found = set()
    for info in pkgutil.iter_modules(tessellate.api.__path__):
        for value in vars(importlib.import_module(f"tessellate.api.{info.name}")).values():
            if not isinstance(value, APIRouter):
                continue
            for route in value.routes:
                calls = {getattr(d.dependency, "__name__", "") for d in getattr(route, "dependencies", [])}
                kind = "runs_on_this_computer" if "runs_on_this_computer" in calls else "this_computer_only"
                if kind == guard and guard in calls:
                    found |= {f"{method} {route.path}" for method in route.methods}
    return found


@pytest.mark.parametrize("guard, listed", [("this_computer_only", HOST_ONLY), ("runs_on_this_computer", RUNS)])
def test_every_act_on_the_computer_is_listed_by_what_it_does(guard, listed):
    assert _guarded(guard) == listed
