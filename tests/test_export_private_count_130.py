"""L-general-130: an export says how many private notes it carries."""

import json

import pytest

from tessellate.core import vault


@pytest.fixture(autouse=True)
def open_vault(session):
    vault.close()
    vault.create(session, "test-passphrase")
    session.commit()
    yield
    vault.close()


def _two_notes(client):
    client.post("/entries", json={"content": "plain note one"})
    secret = client.post("/entries", json={"content": "secret note two"}).json()
    response = client.post(f"/entries/{secret['id']}/privacy", json={"private": True})
    assert response.status_code == 200


def test_json_export_names_its_private_notes(client):
    _two_notes(client)
    response = client.get("/export/json")
    assert response.headers["X-Private-Notes"] == "1"
    assert json.loads(response.text)["private_notes"] == 1


def test_markdown_export_names_its_private_notes(client):
    _two_notes(client)
    assert client.get("/export/markdown").headers["X-Private-Notes"] == "1"


def test_an_export_with_none_says_zero(client):
    client.post("/entries", json={"content": "only a plain note"})
    assert client.get("/export/json").headers["X-Private-Notes"] == "0"
