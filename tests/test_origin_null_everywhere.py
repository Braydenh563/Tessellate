"""`Origin: null` is never this app's own page (L-general-118, backend audit 2026-12-06).

A sandboxed iframe, a `data:` or `file:` page and a redirect chain send it. The rule refused it only on
`/auth/*`, so on a fresh notebook (every route open before a password exists) another site's sandboxed
frame imported notes, emptied the bin, read the JSON export and restored a bundle over the notebook.
The one caller that legitimately sends it is the Python run sandbox (an opaque origin by design,
`api/run_sandbox.py`) fetching its runtime from `/documents/pyodide/`, which holds no notebook data.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from tessellate.api import routes_auth
from tessellate.api import routes_origin_handoff as handoff

NULL = {"Origin": "null"}
LOCAL = "http://127.0.0.1:8795"


@pytest.fixture(autouse=True)
def _fresh():
    routes_auth._active_tokens.clear()
    handoff._held.clear()
    yield
    routes_auth._active_tokens.clear()
    handoff._held.clear()


def _local(client) -> TestClient:  # noqa: ANN001
    return TestClient(client.app, base_url=LOCAL, client=("127.0.0.1", 50000))


@pytest.mark.parametrize(("method", "path"), [
    ("POST", "/import/markdown"),
    ("POST", "/media/upload"),
    ("POST", "/backups"),
    ("POST", "/recycle-bin/empty"),
    ("POST", "/backups/bundle/restore"),
    ("POST", "/entries"),
    ("DELETE", "/entries/1"),
    ("GET", "/export/json"),
    ("GET", "/entries"),
    ("GET", "/backups"),
])
def test_origin_null_is_refused_before_a_password_exists(client, method, path):
    local = _local(client)
    assert local.get("/auth/status").json()["setup_required"] is True
    answer = local.request(method, path, headers=NULL)
    assert answer.status_code == 403, (method, path, answer.status_code)
    assert "another site" in answer.json()["detail"]


def test_origin_null_is_refused_with_a_session_too(client):
    local = _local(client)
    token = local.post("/auth/setup", json={"password": "a long enough password"}).json()["token"]
    signed_in = {"X-Auth-Token": token}
    assert local.get("/export/json", headers=signed_in).status_code == 200
    assert local.get("/export/json", headers={**signed_in, **NULL}).status_code == 403
    assert local.post("/entries", json={"content": "x"}, headers={**signed_in, **NULL}).status_code == 403


def test_no_origin_and_this_apps_own_origin_still_pass(client):
    local = _local(client)
    assert local.get("/export/json").status_code == 200
    assert local.get("/export/json", headers={"Origin": LOCAL}).status_code == 200


@pytest.mark.parametrize("method", ["GET", "HEAD"])
def test_the_python_sandbox_still_reads_its_runtime_with_origin_null(client, method):
    """The run sandbox is an opaque origin on purpose; its fetches of the runtime say `null`."""
    answer = _local(client).request(method, "/documents/pyodide/pyodide.js", headers=NULL)
    assert answer.status_code != 403


def test_the_sandbox_exception_reads_only_and_only_the_runtime(client):
    local = _local(client)
    assert local.post("/documents/pyodide/pyodide.js", headers=NULL).status_code == 403
    assert local.get("/documents/pyodide/../../export/json", headers=NULL).status_code in (403, 404)
    assert local.get("/documents/run-jobs", headers=NULL).status_code == 403


def test_a_null_origin_take_leaves_a_held_hand_off_alone(client):
    """L-general-122 (one item): with Origin null and no session, `/origin-handoff/take` cleared it."""
    local = _local(client)
    assert local.post("/origin-handoff/put", json={"items": {"theme": "dark"}}, headers={"Origin": LOCAL}).status_code == 200
    assert local.post("/origin-handoff/take", headers=NULL).status_code == 403
    taken = local.post("/origin-handoff/take", headers={"Origin": "http://localhost:8795"})
    assert taken.json() == {"items": {"theme": "dark"}}
