"""L-general-735: a Hugging Face token is a secret setting (keyring or 0600 file, never preferences.json), set from
Settings, never sent back, left out of backups and handed to the embedding download."""

from __future__ import annotations


from tessellate.core import deps, embedmodels, secrets_store
from tessellate.core.backup_bundle import _NOT_BACKED_UP

TOKEN = "hf_" + "a1B2" * 9


def test_the_token_is_a_secret_setting_and_not_backed_up():
    assert "hf_token" in secrets_store.SECRET_SETTINGS
    assert "hf_token" in _NOT_BACKED_UP


def test_saving_it_stores_nothing_in_preferences_and_the_status_never_returns_it(client):
    status = client.get("/models/hf-token")
    assert status.json() == {"set": False}
    saved = client.put("/models/hf-token", json={"token": f"  {TOKEN} "})
    assert saved.status_code == 200 and saved.json() == {"set": True}
    again = client.get("/models/hf-token")
    assert TOKEN not in saved.text and TOKEN not in again.text
    config = deps.get_config()
    assert config.get_preference("hf_token", "") == TOKEN
    assert TOKEN not in config.preferences_path.read_text(encoding="utf-8")
    cleared = client.put("/models/hf-token", json={"token": ""})
    assert cleared.json() == {"set": False}
    assert config.get_preference("hf_token", "") == ""


def test_a_token_with_spaces_or_a_novel_is_refused(client):
    spaced = client.put("/models/hf-token", json={"token": "hf token"})
    long = client.put("/models/hf-token", json={"token": "x" * 300})
    assert spaced.status_code == 400 and long.status_code == 400


def test_undo_and_redo_are_one_swap_of_the_saved_and_the_replaced_token(client):
    client.put("/models/hf-token", json={"token": TOKEN})
    client.put("/models/hf-token", json={"token": ""})
    undone = client.post("/models/hf-token/swap")
    assert undone.json() == {"set": True} and deps.get_config().get_preference("hf_token", "") == TOKEN
    redone = client.post("/models/hf-token/swap")
    assert redone.json() == {"set": False} and deps.get_config().get_preference("hf_token", "") == ""


def test_the_embedding_download_sends_it_to_the_hub(client, monkeypatch):
    import sys
    import types

    seen: dict = {}
    fake = types.ModuleType("huggingface_hub")
    fake.snapshot_download = lambda **kw: seen.update(kw)  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "huggingface_hub", fake)
    embedmodels.fetch("BAAI/bge-base-en-v1.5")
    assert seen["token"] is None
    client.put("/models/hf-token", json={"token": TOKEN})
    embedmodels.fetch("BAAI/bge-base-en-v1.5")
    assert seen["token"] == TOKEN
    #: The pinned search model is public, so its request never carries the token (5d70764b72).
    embedmodels.fetch("BAAI/bge-small-en-v1.5")
    assert seen["token"] is False
