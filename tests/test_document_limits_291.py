"""Source text: one test reads the client files, because the rule it keeps is that the two numbers are defined once there; the rest asserts behaviour.

L-documents-291: a code file may be longer than prose; the cap is the type's, named once per side.

Before: every document was cut at 500,000 characters (save 422, import 400,000), which real source files pass.
Now `filetypes.MAX_PROSE_CHARS` (500,000) and `filetypes.MAX_CODE_CHARS` (2,000,000), one definition on the
server, `DOC_MAX_CHARS` on the client, and the message names the limit that applies. 500,000 stays the prose
cap (test_validation_copy); only code moved."""

from __future__ import annotations

import io
import re
from pathlib import Path

from tessellate.core import filetypes

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "frontend" / "js"


def _make(client, file_type: str, content: str = ""):
    made = client.post("/documents", json={"title": "d", "content": content, "file_type": file_type})
    return made


def test_the_two_limits_are_per_type():
    assert filetypes.max_chars("md") == 500_000 and filetypes.max_chars("mmd") == 500_000
    assert filetypes.max_chars("py") == filetypes.max_chars("json") == 2_000_000


def test_a_code_file_over_prose_cap_is_made_and_saved(client):
    made = _make(client, "py", "x" * 600_000)
    assert made.status_code == 201
    saved = client.put(f"/documents/{made.json()['id']}", json={"content": "y" * 1_900_000})
    assert saved.status_code == 200 and len(saved.json()["content"]) == 1_900_000


def test_a_code_file_over_its_cap_names_the_code_limit(client):
    made = _make(client, "py")
    for reply in (
        _make(client, "py", "x" * 2_000_001),
        client.put(f"/documents/{made.json()['id']}", json={"content": "x" * 2_000_001}),
    ):
        assert reply.status_code == 422
        assert "2,000,000 characters" in reply.json()["detail"], reply.json()


def test_prose_keeps_its_cap_on_create_and_save(client):
    made = _make(client, "md")
    assert _make(client, "md", "x" * 500_001).status_code == 422
    reply = client.put(f"/documents/{made.json()['id']}", json={"content": "x" * 500_001})
    assert reply.status_code == 422 and "500,000 characters" in reply.json()["detail"]


def test_the_type_sent_with_the_text_decides(client):
    prose = _make(client, "md")
    to_code = client.put(f"/documents/{prose.json()['id']}", json={"content": "x" * 600_000, "file_type": "py"})
    assert to_code.status_code == 200
    back = client.put(f"/documents/{prose.json()['id']}", json={"content": "x" * 600_000, "file_type": "md"})
    assert back.status_code == 422 and "500,000 characters" in back.json()["detail"]


def test_the_batch_write_uses_the_type_too(client):
    code, prose = _make(client, "py").json()["id"], _make(client, "md").json()["id"]
    ok = client.post("/documents/contents", json={"documents": [{"id": code, "content": "x" * 600_000}]})
    assert ok.status_code == 200
    refused = client.post("/documents/contents", json={"documents": [{"id": prose, "content": "x" * 600_000}]})
    assert refused.status_code == 422 and "500,000 characters" in refused.json()["detail"]


def test_import_keeps_a_code_file_to_the_code_limit(client):
    big = ("x = 1\n" * 100_000).encode()  # 600,000 characters
    body = client.post("/documents/import", files={"file": ("big.py", io.BytesIO(big), "text/plain")}).json()
    assert body["truncated"] is False and len(body["content"]) == 600_000
    huge = ("x = 1\n" * 400_000).encode()  # 2,400,000 characters
    body = client.post("/documents/import", files={"file": ("huge.py", io.BytesIO(huge), "text/plain")}).json()
    assert body["truncated"] is True and body["kept_chars"] == 2_000_000 and len(body["content"]) == 2_000_000


def test_the_client_has_the_same_two_numbers_once():
    kind = (JS / "documents-file-kind.js").read_text(encoding="utf-8")
    mine = re.search(r"const DOC_MAX_CHARS = \{ prose: ([\d_]+), code: ([\d_]+) \};", kind)
    assert mine, "documents-file-kind.js defines DOC_MAX_CHARS"
    assert int(mine[1].replace("_", "")) == filetypes.MAX_PROSE_CHARS and int(mine[2].replace("_", "")) == filetypes.MAX_CODE_CHARS
    for name in ("documents-save.js", "documents-code-format.js"):
        text = (JS / name).read_text(encoding="utf-8")
        assert "docMaxChars(" in text, name
        assert "500000" not in text and "500,000" not in text, name
