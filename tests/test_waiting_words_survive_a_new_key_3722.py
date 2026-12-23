"""What waits sealed in a browser still opens after the vault is given a new key.

The key a page seals drafts, unsent notes and staged files with is made from the vault's, so a rotation
made every one of them unreadable, in this browser and on every phone, and dropped the private drafts the
server holds for a page (`kept-words.enc`)."""

from __future__ import annotations

import json

import pytest

from tessellate.core import browser_keys, crypto, deps, sealed_rekey
from tests.test_held_files_3340 import _keys, signed_in  # noqa: F401  # a fixture

PASSWORD = "first-pass"


def _rotate(client) -> None:
    done = client.post("/auth/rotate-vault-key", json={"current_password": PASSWORD})
    assert done.status_code == 200, done.text
    client.headers.update({"X-Auth-Token": done.json()["token"]})


def test_the_keys_before_are_handed_out_newest_first(signed_in):  # noqa: F811
    first = _keys(signed_in)
    assert "older" not in first
    _rotate(signed_in)
    second = _keys(signed_in)
    assert second["vault"] != first["vault"] and [one["vault"] for one in second["older"]] == [first["vault"]]
    _rotate(signed_in)
    assert [one["vault"] for one in _keys(signed_in)["older"]] == [second["vault"], first["vault"]]


def test_a_private_spaces_older_key_waits_for_the_spaces_lock(signed_in, monkeypatch):  # noqa: F811
    _rotate(signed_in)
    monkeypatch.setattr("tessellate.api.routes_kept_words.spacelock.opened", lambda token: False)
    assert [one["space"] for one in _keys(signed_in)["older"]] == [None]
    monkeypatch.setattr("tessellate.api.routes_kept_words.spacelock.opened", lambda token: True)
    assert all(one["space"] for one in _keys(signed_in)["older"])


def test_a_draft_the_server_holds_is_still_there(signed_in):  # noqa: F811
    note = signed_in.post("/entries", json={"content": "osprey", "private": True}).json()["id"]
    signed_in.put("/kept-words", json={"held": {f"note:{note}": "osprey nest"}})
    _rotate(signed_in)
    assert signed_in.get("/kept-words").json()["held"] == {f"note:{note}": "osprey nest"}


@pytest.mark.parametrize("times", [1, 2])
def test_a_rotation_cut_off_before_the_files_moved_is_finished_from_its_marker(signed_in, times):  # noqa: F811
    folder, old, new = deps.get_config().data_dir, crypto.new_dek(), crypto.new_dek()
    (folder / browser_keys.KEPT_WORDS).write_text(crypto.encrypt(old, "{}"), encoding="utf-8")
    assert sealed_rekey.begin(folder, old, new)
    for _ in range(times):  # a kill after the move and before the marker went: done again, nothing twice
        browser_keys.carry(folder, old, new)
    assert sealed_rekey.resume(folder, new) and not (folder / sealed_rekey.MARKER).exists()
    assert browser_keys.older(folder, new) == [{scope: browser_keys.made_from(old, scope) for scope in browser_keys.SCOPES}]
    assert json.loads(crypto.decrypt(new, (folder / browser_keys.KEPT_WORDS).read_text(encoding="utf-8"))) == {}


def test_the_older_keys_rest_as_ciphertext(signed_in):  # noqa: F811
    first = _keys(signed_in)["vault"]
    _rotate(signed_in)
    assert first not in (deps.get_config().data_dir / browser_keys.FILE).read_text(encoding="utf-8")
