"""Text the store cannot hold is a 422, never a 500 (audit 2026-12-21, B2 to B4)."""

from __future__ import annotations

import pytest

JSON = {"content-type": "application/json"}


@pytest.mark.parametrize(
    ("method", "url", "body"),
    [
        ("PUT", "/models/hf-token", '{"token":"\\ud800"}'),
        ("PUT", "/entries/{n}/properties", '{"properties":{"k":"\\ud800"}}'),
    ],
)
def test_lone_surrogate_is_422(client, method, url, body):
    n = client.post("/entries", json={"content": "x"}).json()["id"]
    assert client.request(method, url.format(n=n), content=body, headers=JSON).status_code == 422


def test_nul_in_property_key_is_not_a_500(client):
    n = client.post("/entries", json={"content": "x"}).json()["id"]
    r = client.put(f"/entries/{n}/properties", content='{"properties":{"a\\u0000b":"x"}}', headers=JSON)
    assert r.status_code < 500


def test_nul_in_backup_name_is_404(client):
    assert client.get("/backups/summary?name=%00").status_code == 404
