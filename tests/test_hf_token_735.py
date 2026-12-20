"""L-general-735: a Hugging Face token is a secret setting (keyring or 0600 file, never preferences.json), set from
Settings, never sent back, left out of backups and handed to the embedding download."""

from __future__ import annotations

import json

from tessellate.core import deps, embedmodels, secrets_store
from tessellate.core.backup_bundle import _NOT_BACKED_UP

TOKEN = "hf_" + "a1B2" * 9


def test_the_token_is_a_secret_setting_and_not_backed_up():
    assert "hf_token" in secrets_store.SECRET_SETTINGS
    assert "hf_token" in _NOT_BACKED_UP


def test_saving_it_stores_nothing_in_preferences_and_the_status_never_returns_it(client):
    assert client.get("/models/hf-token").json() == {"set": False}
    saved = client.put("/models/hf-token", json={"token": f"  {TOKEN} "})
    assert saved.status_code == 200 and saved.json() == {"set": True}
    assert TOKEN not in saved.text and TOKEN not in client.get("/models/hf-token").text
    config = deps.get_config()
    assert config.get_preference("hf_token", "") == TOKEN
    assert TOKEN not in config.preferences_path.read_text(encoding="utf-8")
    assert client.put("/models/hf-token", json={"token": ""}).json() == {"set": False}
    assert config.get_preference("hf_token", "") == ""


def test_a_token_with_spaces_or_a_novel_is_refused(client):
    assert client.put("/models/hf-token", json={"token": "hf token"}).status_code == 400
    assert client.put("/models/hf-token", json={"token": "x" * 300}).status_code == 400


def test_the_embedding_download_sends_it_to_the_hub(client, monkeypatch):
    import sys
    import types

    seen: dict = {}
    fake = types.ModuleType("huggingface_hub")
    fake.snapshot_download = lambda **kw: seen.update(kw)  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "huggingface_hub", fake)
    embedmodels.fetch("BAAI/bge-small-en-v1.5")
    assert seen["token"] is None
    client.put("/models/hf-token", json={"token": TOKEN})
    embedmodels.fetch("BAAI/bge-small-en-v1.5")
    assert seen["token"] == TOKEN
