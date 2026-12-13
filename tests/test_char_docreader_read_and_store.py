"""Characterisation of docreader._read_and_store (complexity seed L-world-class-916):
what it returns and writes at each early exit and in the describe step."""

from __future__ import annotations

import pytest

from tessellate.ai import captioning, docreader
from tessellate.api import routes_files
from tessellate.core import deps, jobs
from tessellate.core.database import Attachment


class _Ollama:
    running = True

    def is_running(self):
        return self.running


class _Models:
    def utility_model(self):
        return "fake-utility"


@pytest.fixture()
def rig(client, session, monkeypatch):
    monkeypatch.setattr(routes_files.docreader, "read_in_background", lambda fid: None)
    ollama = _Ollama()
    monkeypatch.setattr(deps, "get_ollama", lambda: ollama)
    monkeypatch.setattr(deps, "get_model_manager", _Models)
    calls = []
    monkeypatch.setattr(captioning, "describe_document", lambda text, m, o: calls.append(text) or "A described file.")
    entry = client.post("/entries", json={"content": "host"}).json()
    made = client.post(
        f"/entries/{entry['id']}/files", files={"file": ("h.md", b"# Title\n\nbody text here", "text/markdown")}
    ).json()
    file_id = made.get("id") or made["files"][0]["id"]
    row = session.get(Attachment, file_id)
    row.ocr_text = row.caption = None
    session.commit()
    return file_id, row, ollama, calls


def _run(file_id, handed=None):
    return docreader._read_and_store(file_id, handed)


def _fresh(session, row):
    session.refresh(row)
    return row.ocr_text, row.caption


def test_text_then_description_are_stored_and_returned(session, rig):
    file_id, row, _, calls = rig
    assert _run(file_id) == "A described file."
    assert _fresh(session, row) == ("# Title\n\nbody text here", "A described file.")
    assert calls == ["# Title\n\nbody text here"]


def test_both_already_there_returns_the_caption_without_work(session, rig):
    file_id, row, _, calls = rig
    row.ocr_text, row.caption = "t", "c"
    session.commit()
    assert _run(file_id) == "c" and calls == []


def test_a_caption_with_no_text_gets_its_text_and_is_not_redescribed(session, rig):
    file_id, row, _, calls = rig
    row.caption = "typed"
    session.commit()
    assert _run(file_id) == "typed" and calls == []
    assert _fresh(session, row) == ("# Title\n\nbody text here", "typed")


def test_nothing_readable_returns_none(session, rig, monkeypatch):
    file_id, row, _, calls = rig
    monkeypatch.setattr(docreader, "_extract", lambda path, name: "")
    assert _run(file_id) is None and calls == [] and _fresh(session, row) == (None, None)


def test_a_stop_after_the_text_is_kept_skips_the_model(session, rig, monkeypatch):
    file_id, row, _, calls = rig

    def stop():
        raise jobs.JobStopped("stop")

    monkeypatch.setattr(jobs, "check_stop", stop)
    with pytest.raises(jobs.JobStopped):
        _run(file_id)
    assert calls == [] and _fresh(session, row)[0] == "# Title\n\nbody text here"


def test_no_running_model_keeps_the_text_and_returns_none(session, rig):
    file_id, row, ollama, calls = rig
    ollama.running = False
    assert _run(file_id) is None and calls == []
    assert _fresh(session, row) == ("# Title\n\nbody text here", None)


def test_a_failing_describer_returns_none(session, rig, monkeypatch):
    file_id, row, _, _ = rig

    def boom(*a):
        raise RuntimeError("model down")

    monkeypatch.setattr(captioning, "describe_document", boom)
    assert _run(file_id) is None and _fresh(session, row)[1] is None


def test_an_empty_description_returns_none(session, rig, monkeypatch):
    file_id, row, _, _ = rig
    monkeypatch.setattr(captioning, "describe_document", lambda *a: "")
    assert _run(file_id) is None and _fresh(session, row)[1] is None


def test_a_description_that_lost_the_race_returns_the_one_that_won(session, rig, monkeypatch):
    file_id, row, _, _ = rig

    def late(text, m, o):
        row.caption = "typed meanwhile"
        session.commit()
        return "automatic"

    monkeypatch.setattr(captioning, "describe_document", late)
    assert _run(file_id) == "typed meanwhile"
    assert _fresh(session, row)[1] == "typed meanwhile"


def test_an_escaping_stored_name_is_refused_with_one_warning(session, rig, caplog):
    file_id, row, _, calls = rig
    row.stored_name = "../../x"
    session.commit()
    with caplog.at_level("WARNING", logger=docreader.logger.name):
        assert _run(file_id) is None
    assert [r.getMessage() for r in caplog.records] == ["refusing to read an attachment outside the uploads directory"]
    assert calls == []


def test_a_private_space_file_is_read_through_the_private_path_and_never_described(session, rig, monkeypatch):
    file_id, row, _, calls = rig
    seen = []
    monkeypatch.setattr(docreader.sealed_files, "wanted", lambda s, ws: True)
    monkeypatch.setattr(docreader, "_read_private", lambda s, r, p, handed: seen.append(handed))
    assert _run(file_id, ("tok", "space")) is None
    assert seen == [("tok", "space")] and calls == []


def test_a_file_that_is_not_plain_on_disk_is_left(session, rig, monkeypatch):
    file_id, row, _, calls = rig
    monkeypatch.setattr(docreader.sealed_files, "plain_file", lambda p: False)
    assert _run(file_id) is None and calls == [] and _fresh(session, row) == (None, None)
