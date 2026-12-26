"""Source text: the sandbox fetches its runtime in a browser worker, so that loader is read as text. `Origin: null` is never this app's own page (L-general-118, backend audit 2026-12-06).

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
    put = local.post("/origin-handoff/put", json={"items": {"theme": "dark"}}, headers={"Origin": LOCAL})
    assert put.status_code == 200
    # The take carries the put's secret since L-general-456; the null origin is still refused with it.
    secret = {"secret": put.json()["secret"]}
    assert local.post("/origin-handoff/take", json=secret, headers=NULL).status_code == 403
    taken = local.post("/origin-handoff/take", json=secret, headers={"Origin": "http://localhost:8795"})
    assert taken.json() == {"items": {"theme": "dark"}}


def test_every_runtime_file_reads_with_origin_null_and_nothing_nested_does(client, tmp_path, monkeypatch):
    """L-general-171: the exception admits one file directly under `/documents/pyodide/`. The sandbox
    loads `pyodide.mjs` and `loadPyodide({indexURL})` fetches the others by bare name from that folder
    (no `loadPackage`: the core release has no packages), so every file the extra unpacks is flat. Each
    reads (200) through the null-origin path; a nested or `..` path is refused before any route."""
    from pathlib import Path

    from tessellate.core import extras

    pyodide = extras.EXTRAS_BY_ID["pyodide"]
    names = [file for download in pyodide.downloads for _member, file in download.members]
    assert names and all("/" not in name for name in names)
    for name in names:
        (tmp_path / name).write_bytes(b"x")
    monkeypatch.setattr(extras, "download_ready", lambda extra_id: tmp_path if extra_id == "pyodide" else None)
    local = _local(client)
    for name in names:
        assert local.get(f"/documents/pyodide/{name}", headers=NULL).status_code == 200, name
    for nested in ("pkgs/numpy.whl", "a/pyodide.mjs", "..%2Fpyodide.mjs", "%2E%2E/x"):
        assert local.get(f"/documents/pyodide/{nested}", headers=NULL).status_code in (403, 404), nested
    assert local.get("/documents/pyodide/pkgs/numpy.whl", headers=NULL).status_code == 403
    worker = (Path(__file__).resolve().parents[1] / "src/tessellate/api/run_sandbox_assets/py_worker.js").read_text(encoding="utf-8")
    assert "indexURL: BASE" in worker and "loadPackage" not in worker and "micropip" not in worker
