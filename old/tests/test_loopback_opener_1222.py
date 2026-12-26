"""Asking this computer's own ports needs no certificates and no proxy (2026-12-22).

The launcher and the running-copies check asked `127.0.0.1` through urllib's `build_opener`, which always adds an https
handler: every question read all the certificates the system trusts, and on a background thread it crashed the process
when another thread set an environment variable at that moment."""

from __future__ import annotations

import http.server
import threading
import urllib.error

import pytest

from tessellate.core import instance_lock
from tessellate.core.netbind import loopback_opener


class _Says(http.server.BaseHTTPRequestHandler):
    def do_GET(self):  # noqa: N802  (the name the server calls)
        found = self.path == "/health"
        self.send_response(200 if found else 404)
        self.end_headers()
        self.wfile.write(b'{"app": "Tessellate", "instance": "abc"}' if found else b"")

    def log_message(self, *args):
        pass


@pytest.fixture()
def port():
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _Says)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield server.server_address[1]
    server.shutdown()
    server.server_close()


def test_it_reads_no_certificates_and_asks_no_proxy(port, monkeypatch) -> None:
    def never(*_args, **_kwargs):
        raise AssertionError("certificates were read for a loopback address")

    monkeypatch.setattr("ssl.create_default_context", never)
    monkeypatch.setattr("http.client._create_https_context", never, raising=False)
    monkeypatch.setenv("http_proxy", "http://127.0.0.1:9")
    assert instance_lock.served_instance(port) == "abc"


def test_a_refusal_is_an_error_and_https_is_not_spoken(port) -> None:
    with pytest.raises(urllib.error.HTTPError):
        loopback_opener().open(f"http://127.0.0.1:{port}/missing", timeout=2)
    with pytest.raises(urllib.error.URLError):
        loopback_opener().open("https://127.0.0.1/health", timeout=2)
