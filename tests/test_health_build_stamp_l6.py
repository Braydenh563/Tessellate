"""/health says which build and which notebook is answering (L-general-6): the
source commit, when this server started, the data directory id, and whether
that directory can be written."""

from __future__ import annotations

import os
import re

from tessellate.core import buildstamp


def test_health_carries_the_build_stamp(client):
    body = client.get("/health").json()
    assert re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ", body["started_at"])
    assert isinstance(body["source_commit"], str)
    assert len(body["data_dir_id"]) >= 8
    assert body["data_dir_writable"] is True


def test_the_commit_comes_from_the_environment_first(monkeypatch):
    buildstamp.source_commit.cache_clear()
    monkeypatch.setenv("TESSELLATE_COMMIT", "abc1234def5678abc1234def5678abc1234def56")
    assert buildstamp.source_commit() == "abc1234def5678abc1234def5678abc1234def56"
    buildstamp.source_commit.cache_clear()


def test_a_missing_commit_is_an_empty_string_not_an_error(monkeypatch, tmp_path):
    buildstamp.source_commit.cache_clear()
    monkeypatch.delenv("TESSELLATE_COMMIT", raising=False)
    monkeypatch.setattr(buildstamp, "_ROOT", tmp_path)
    assert buildstamp.source_commit() == ""
    buildstamp.source_commit.cache_clear()


def test_an_unwritable_data_dir_is_reported(tmp_path):
    locked = tmp_path / "locked"
    locked.mkdir()
    locked.chmod(0o500)
    try:
        if os.access(locked, os.W_OK):  # running as root: permissions do not bind
            return
        assert buildstamp.data_dir_writable(locked) is False
    finally:
        locked.chmod(0o700)
    assert buildstamp.data_dir_writable(tmp_path) is True
