"""Source text: the three import callers must read the route's `truncated` flag, and only the callers' text shows that.

L-documents-206: a 600,000-character file kept its first 400,000 characters
and the toast said only "Added". The route now says what it kept, and every
caller says so to the person through one helper.
"""

from __future__ import annotations

import io

from pathlib import Path

JS = Path(__file__).resolve().parents[1] / "frontend" / "js"


def test_import_over_the_cap_reports_what_it_kept(client):
    big = ("x = 1\n" * 100_000).encode()
    r = client.post("/documents/import", files={"file": ("big.js", io.BytesIO(big), "text/plain")})
    assert r.status_code == 201
    body = r.json()
    assert body["truncated"] is True
    assert body["kept_chars"] == 400_000
    assert len(body["content"]) == 400_000


def test_all_import_callers_use_the_one_helper():
    assert "toast.importCut = function (" in (JS / "status.js").read_text()
    for name in ("library-skills-docs.js", "chat-docs.js", "palette.js"):
        assert "toast.importCut" in (JS / name).read_text(), name
