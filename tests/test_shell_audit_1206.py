"""Shell audit 2026-12-06: small fixes, one test each (LEDGER L-general-141 and 142, L-ui-modernisation-354 on)."""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

from fastapi.testclient import TestClient

from tests._app_js import frontend_text

JS = Path(__file__).resolve().parents[1] / "frontend" / "js"


def _node(script: str) -> str:
    return subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True, timeout=60).stdout.strip()


def test_typed_folder_path_is_sent_as_json_and_a_422_never_names_an_index():
    text = (JS / "settings-data.js").read_text(encoding="utf-8")
    assert "body: JSON.stringify({ path: pathInput })" in text
    status = frontend_text("status.js")
    head = status[status.index("const GENERIC_HTTP_DETAIL"):]
    func = head[: head.index("\n}\n") + 3]
    detail = json.dumps([{"type": "missing", "loc": ["body", 1], "msg": "x"}])
    said = _node(func + f"console.log(plainHttpError(422, {detail}))")
    assert "Check the 1" not in said


def test_first_run_refuses_a_password_of_only_spaces(client: TestClient):
    reply = client.post("/auth/setup", json={"password": " " * 8})
    assert reply.status_code == 400
    assert "only spaces" in reply.json()["detail"]
    short = client.post("/auth/setup", json={"password": "abcde"})
    assert short.status_code == 400
