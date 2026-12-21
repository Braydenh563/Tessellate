"""The MCP stdio server and the `tool` CLI run in their own process, so they install the Offline lock too (audit 2026-12-21, H2)."""

from __future__ import annotations

import pytest

from tessellate import mcp_server
from tessellate.core import egress


@pytest.fixture(autouse=True)
def _reset():
    yield
    egress.set_offline_lock(False)


def test_process_start_applies_the_saved_lock(client):
    client.put("/preferences", json={"offline_lock": True})
    egress.set_offline_lock(False)  # a fresh process starts with it off
    mcp_server._start_process()
    assert egress.installed() and egress.offline_lock() is True
