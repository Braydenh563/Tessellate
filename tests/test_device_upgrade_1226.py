"""The upgrade check (packaging/device_upgrade.py) writes one of each thing by the app's own routes and notices one that changed."""

import importlib.util
from pathlib import Path

import pytest

_SPEC = importlib.util.spec_from_file_location("device_upgrade", Path(__file__).parents[1] / "packaging" / "device_upgrade.py")
device_upgrade = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(device_upgrade)


@pytest.fixture()
def ask(client):
    client.headers["X-Auth-Token"] = client.post("/auth/setup", json={"password": "testpassword123"}).json()["token"]

    def call(path, body=None, method=None):
        reply = client.request(method or ("GET" if body is None else "POST"), path, json=body)
        assert reply.status_code < 300, f"{path}: {reply.text}"
        return reply.json()

    return call


def test_one_of_each_kind_is_written_and_read_back(ask):
    kept = device_upgrade.fill(ask)
    assert {kind: bool(rows) for kind, rows in kept.items()} == dict.fromkeys(kept, True)
    assert [content for content, _tags, private, _made in kept["notes"] if private] == [device_upgrade.SECRET]
    assert device_upgrade.state(ask) == kept


@pytest.mark.parametrize("path, body, kind", [("/documents/{document}", None, "documents"), ("/preferences", {"recycle_bin_days": 30}, "settings")])
def test_a_thing_that_did_not_survive_is_named(ask, client, tmp_path, path, body, kind):
    kept = device_upgrade.fill(ask)
    if body is None:
        assert client.delete(path.format(document=ask("/documents")[0]["id"])).status_code < 300
    else:
        ask(path, body, "PUT")
    with pytest.raises(AssertionError, match=f'changed by the upgrade: {{"{kind}"'):
        device_upgrade.compare(ask, kept, tmp_path)
