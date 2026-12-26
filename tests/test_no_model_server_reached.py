"""The suite is the same with and without a model server on this machine (tests/_no_model_server.py)."""

from __future__ import annotations

import socket

import pytest

from tessellate.core import deps
from tests import _no_model_server


@pytest.fixture
def server_on(monkeypatch):
    """A real listener on a port of ours, named as a dialect's default."""
    listener = socket.create_server(("127.0.0.1", 0))
    port = listener.getsockname()[1]
    monkeypatch.setitem(deps.DEFAULT_BASE_URLS, "ollama", f"http://localhost:{port}")
    yield port
    listener.close()


def test_a_running_server_on_a_default_port_is_refused(server_on, monkeypatch):
    monkeypatch.delenv("TESSELLATE_EVALS_URL", raising=False)
    with pytest.raises(ConnectionRefusedError):
        socket.create_connection(("127.0.0.1", server_on), timeout=2)


def test_the_evals_reach_the_server_they_name(server_on, monkeypatch):
    monkeypatch.setenv("TESSELLATE_EVALS_URL", f"http://127.0.0.1:{server_on}/v1")
    socket.create_connection(("127.0.0.1", server_on), timeout=2).close()


def test_the_guard_covers_both_dialects(monkeypatch):
    monkeypatch.delenv("TESSELLATE_EVALS_URL", raising=False)
    assert _no_model_server.closed_ports() == {11434, 1234}
