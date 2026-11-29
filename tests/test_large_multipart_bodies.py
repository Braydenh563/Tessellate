"""Uploads past the 16 MB JSON cap still reach their routes (dependabot #279, #277).

FastAPI 0.164/0.165 added `max_body_size` and `form_limits`; python-multipart
0.0.34 reworked its parser buffering. Their defaults (no body limit; Starlette's
1,000 files and fields, 1 MB per text field) are not below this app's own caps
(`security.JSON_BODY_BYTES` for JSON, the upload cap for multipart, import's
`MAX_FILES`), so nothing is set on the app. These hold that, with the body sent
chunked, the way a browser streams a large file.
"""

from __future__ import annotations

import io
import os
import zipfile

import fastapi
import pytest

from tessellate.core import security

BOUNDARY = "tessellateboundary"


def _version(text: str) -> tuple[int, ...]:
    return tuple(int(part) for part in text.split(".")[:3] if part.isdigit())


def _multipart(parts: list[tuple[str, str, str, bytes]]):
    """(field, filename, type, bytes) parts as a chunked body generator."""
    def body():  # noqa: ANN202
        for field, filename, kind, data in parts:
            yield (
                f'--{BOUNDARY}\r\nContent-Disposition: form-data; name="{field}"; filename="{filename}"\r\n'
                f"Content-Type: {kind}\r\n\r\n"
            ).encode()
            for start in range(0, len(data), 256 * 1024):
                yield data[start : start + 256 * 1024]
            yield b"\r\n"
        yield f"--{BOUNDARY}--\r\n".encode()

    return body()


HEADERS = {"content-type": f"multipart/form-data; boundary={BOUNDARY}"}


def test_the_installed_fastapi_is_the_one_with_body_limits():
    assert _version(fastapi.__version__) >= (0, 165, 0)


def test_a_chunked_board_folder_above_16_mb_exports(client):
    png = b"\x89PNG\r\n\x1a\n" + os.urandom(18 * 1024 * 1024)
    assert len(png) > security.JSON_BODY_BYTES
    svg = b'<svg xmlns="http://www.w3.org/2000/svg" width="1" height="1"></svg>'
    body = _multipart([("svg", "b.svg", "image/svg+xml", svg), ("png", "b.png", "image/png", png)])
    out = client.post("/export/board-folder", content=body, headers=HEADERS)
    assert out.status_code == 200, out.text[:200]
    names = zipfile.ZipFile(io.BytesIO(out.content)).namelist()
    assert "board/board.png" in names


@pytest.mark.parametrize("count", [1, 1200])
def test_a_chunked_import_above_16_mb_reaches_the_import(client, count):
    """One 17 MB file, and 1,200 files (past Starlette's 1,000 default) adding up past 16 MB."""
    size = (17 * 1024 * 1024) // count
    filler = "x" * size
    parts = [("files", f"n{i}.md", "text/markdown", f"# Note {i}\n\n{filler}\n".encode()) for i in range(count)]
    body = _multipart(parts)
    out = client.post("/import/app?source=obsidian&dry_run=true", content=body, headers=HEADERS)
    assert out.status_code in (200, 201), out.text[:200]
