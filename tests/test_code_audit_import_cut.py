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
    #: L-documents-291 moved this: a code file keeps up to the code limit (2,000,000), prose its 400,000.
    big = ("x = 1\n" * 400_000).encode()
    r = client.post("/documents/import", files={"file": ("big.js", io.BytesIO(big), "text/plain")})
    assert r.status_code == 201
    body = r.json()
    assert body["truncated"] is True
    assert body["kept_chars"] == 2_000_000
    assert len(body["content"]) == 2_000_000


def test_all_import_callers_use_the_one_helper():
    """Source text: every caller of the import route must use one helper; no request shows it."""
    helper = (JS / "status-late.js").read_text().split("toast.importFile = ", 1)[1].split("\n};", 1)[0]
    assert "truncated" in helper and "kept_chars" in helper
    for name in ("library-skills-docs.js", "chat-docs.js", "palette.js", "attachment-actions.js"):
        assert "toast.importFile(" in (JS / name).read_text(), name
