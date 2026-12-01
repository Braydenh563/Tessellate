"""Characterisation of RevalidatedStatic._precompressed's decisions (complexity seed L-world-class-916), driven
directly with a FileResponse and a scope: when it hands the response back untouched, and what it builds otherwise."""

from __future__ import annotations

import asyncio
import gzip
from pathlib import Path

import pytest
from starlette.responses import FileResponse, Response

from tessellate.api import app as app_mod


@pytest.fixture()
def static(tmp_path, monkeypatch):
    monkeypatch.setattr(app_mod.RevalidatedStatic, "_gzip_cache", {})
    def gzipped(path, m, s, strip=False):
        with Path(path).open("rb") as source:
            return gzip.compress(source.read())

    monkeypatch.setattr(app_mod, "_static_gzip", gzipped)
    (tmp_path / "a.css").write_text("body{color:red}" * 100, encoding="utf-8")
    (tmp_path / "tiny.css").write_text("a{}", encoding="utf-8")
    (tmp_path / "b.png").write_bytes(b"\x89PNG" * 400)
    return tmp_path, app_mod.RevalidatedStatic(directory=tmp_path)


def _run(static, name, method="GET", gz=True, headers=(), strip=False, status=200, media=None):
    folder, app = static
    path = folder / name
    response = FileResponse(path, status_code=status, media_type=media, stat_result=path.stat())
    raw = [(b"accept-encoding", b"gzip" if gz else b"identity"), *headers]
    scope = {"type": "http", "method": method, "headers": raw}
    return response, asyncio.run(app._precompressed(response, scope, strip))


@pytest.mark.parametrize(
    "kwargs",
    [
        {"status": 304},
        {"method": "POST"},
        {"method": "OPTIONS"},
        {"gz": False},
        {"method": "HEAD"},
        {"headers": ((b"range", b"bytes=0-5"),)},
        {"name": "b.png"},
        {"name": "tiny.css"},
    ],
)
def test_these_come_back_untouched(static, kwargs):
    kwargs = {"name": "a.css", **kwargs}
    response, out = _run(static, **kwargs)
    assert out is response


def test_a_non_file_response_is_untouched(static):
    folder, app = static
    plain = Response("x")
    assert asyncio.run(app._precompressed(plain, {"method": "GET", "headers": []}, False)) is plain


def test_a_gzip_client_gets_the_gzip_bytes_with_vary(static):
    response, out = _run(static, "a.css")
    assert out is not response and out.headers["content-encoding"] == "gzip" and out.headers["vary"] == "Accept-Encoding"
    with (static[0] / "a.css").open("rb") as source:
        original = source.read()
    assert gzip.decompress(out.body) == original
    assert out.media_type.startswith("text/css")


def test_strip_serves_plain_bytes_to_a_client_that_wants_no_gzip_and_head_has_no_body(static):
    response, out = _run(static, "tiny.css", gz=False, strip=True)
    assert "content-encoding" not in out.headers and out.body == b"a{}" and out.headers["vary"] == "Accept-Encoding"
    response, out = _run(static, "tiny.css", method="HEAD", gz=True, strip=True)
    assert out.body == b"" and out.headers["content-length"] == str(len(gzip.compress(b"a{}")))
    response, out = _run(static, "b.png", gz=True, strip=True)
    assert out is not response


def test_the_cache_is_used_until_the_file_changes(static, monkeypatch):
    calls = []
    monkeypatch.setattr(app_mod, "_static_gzip", lambda path, m, s, strip=False: calls.append(1) or gzip.compress(b"x"))
    _run(static, "a.css")
    _run(static, "a.css")
    assert len(calls) == 1
    (static[0] / "a.css").write_text("body{color:blue}" * 100, encoding="utf-8")
    _run(static, "a.css")
    assert len(calls) == 2
