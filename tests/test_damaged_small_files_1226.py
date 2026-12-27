"""A small file the app keeps beside the notebook, damaged on the disk, costs what was in it and nothing more
(L-general-6552; the live run is `scripts/bad_days.py torn_files`)."""

from pathlib import Path

import pytest
from fastapi import HTTPException

from tessellate.core import deps, opening, secrets_store, undo_bin

RUBBISH = b"\x00\xff{not json"


@pytest.mark.parametrize("raw", [b"", RUBBISH], ids=["empty", "rubbish"])
def test_a_setting_is_saved_over_a_damaged_opening_file(client, raw):
    path = Path(deps.get_config().data_dir) / opening.FILE_NAME
    path.write_bytes(raw)
    saved = client.put("/preferences", json={"timezone": "Europe/London"})
    assert saved.status_code == 200, saved.text
    read = client.get("/preferences").json()
    assert read["timezone"] == "Europe/London"
    assert path.read_text(encoding="utf-8").startswith("{"), "made again"


@pytest.mark.parametrize("raw", [b"", RUBBISH, b"[]", b'{"kind": "note"}'])
def test_an_undo_whose_record_is_damaged_says_it_cannot(tmp_path, raw):
    token = undo_bin.stash(tmp_path, "note", {"words": 1})
    undo_bin._folder(tmp_path, token).joinpath("stash.json").write_bytes(raw)
    with pytest.raises(HTTPException) as refused:
        undo_bin.take(tmp_path, "note", token)
    assert refused.value.status_code == 404


def test_a_damaged_secret_reads_as_none_kept(tmp_path, monkeypatch):
    monkeypatch.setattr(secrets_store, "_keyring", lambda _dir: None)
    secrets_store._write_file(tmp_path, "hf_token", "abc")
    secrets_store._file(tmp_path, "hf_token").write_bytes(RUBBISH)
    assert secrets_store.read(tmp_path, "hf_token") == ""
