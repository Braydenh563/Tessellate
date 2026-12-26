"""An app that now carries search by meaning, over a data folder from before it did
(LEDGER 2900, the review of 2026-12-22): an earlier No stays a no, an older speech model
still counts, and files gone from the bundled folder are said, not hidden."""

from __future__ import annotations

import json
import sys
import types

import pytest

from tessellate.ai import vad
from tessellate.entry import settings_apply
from tessellate.core import bundled, bundled_extras, deps, embedmodels, extra_downloads, extras
from tests import _fake_fastembed
from tests._fake_fastembed import BGE
from tests.test_bundled_search_2901 import E5, engine, hub, served, shipped  # noqa: F401  # fixtures


def _answered(yes: bool) -> None:
    config = deps.get_config()
    config.set_preference("semantic_auto_install", yes)
    config.set_preference("semantic_choice_made", True)


def _row(extra_id: str) -> dict:
    return next(row for row in extras.status() if row["id"] == extra_id)


def _start() -> None:
    bundled_extras.settle_earlier_answer(deps.get_config())


# --- an earlier No ----------------------------------------------------------------


def test_a_no_from_before_the_upgrade_keeps_it_off(shipped, engine):  # noqa: F811
    _answered(False)
    _start()
    assert deps.get_embeddings().embed_text("a note") is None
    assert engine.loads == []
    assert _row("semantic")["off"] is True


def test_turn_on_after_that_no_lasts_past_the_next_start(served, engine):  # noqa: F811
    _answered(False)
    _start()
    assert served.post("/extras/semantic/bundled", json={"on": True}).status_code == 200
    _start()
    assert bundled.switched_off("semantic") is False
    assert deps.get_embeddings().embed_text("a note") is not None


@pytest.mark.parametrize("answer", [None, True])
def test_a_new_install_and_an_earlier_yes_have_it_on(shipped, answer):  # noqa: F811
    if answer is not None:
        _answered(answer)
    _start()
    assert bundled.switched_off("semantic") is False
    assert deps.get_embeddings().embed_text("a note") is not None


def test_a_no_said_after_the_first_start_is_about_that_download(shipped):  # noqa: F811
    """The question now only comes up for another model; no to that one is not a no to search by meaning."""
    _start()
    _answered(False)
    _start()
    assert bundled.switched_off("semantic") is False


def test_a_no_beside_a_working_copy_keeps_what_worked(shipped, hub):  # noqa: F811
    """The same switch, off, also meant "don't repair it by yourself": search by meaning was on."""
    _fake_fastembed.snapshot(hub, rev="0ld")
    _answered(False)
    _start()
    assert bundled.switched_off("semantic") is False


def test_a_source_checkout_settles_nothing(app_state):
    _answered(False)
    _start()
    assert deps.get_config().get_preference("bundled_off") is None


def test_the_app_settles_it_before_the_model_is_warmed(monkeypatch):
    from tessellate.api import app as app_module

    import inspect

    source = inspect.getsource(app_module)
    assert source.index("settle_earlier_answer(") < source.index("start_warmup(")


# --- files missing from the bundled folder ------------------------------------------


@pytest.fixture
def broken(shipped):  # noqa: F811
    (shipped / "meaning" / "model_optimized.onnx").unlink()
    return shipped


def test_the_row_says_the_files_are_missing(broken):
    row = _row("semantic")
    assert row["bundled"] is True and row["damaged"] is True


def test_the_row_of_a_whole_copy_does_not(shipped):  # noqa: F811
    assert _row("semantic")["damaged"] is False
    assert _row("vad")["damaged"] is False


def test_the_search_error_says_so_too_and_asks_nothing(broken):
    service = deps.get_embeddings()
    assert service.embed_text("a note") is None
    assert "came with the app are missing or damaged" in service.last_error
    assert "Settings, Packages" in service.last_error
    assert service.awaiting_consent is False


def test_an_empty_folder_reads_the_same(shipped):  # noqa: F811
    for item in (shipped / "meaning").iterdir():
        item.unlink()
    (shipped / "meaning").rmdir()
    assert _row("semantic")["damaged"] is True


def test_a_packaged_app_with_the_whole_folder_gone_reads_the_same(app_state, hub, tmp_path, monkeypatch):  # noqa: F811
    home = tmp_path / "_internal"
    (home / "fastembed").mkdir(parents=True)
    (home / "fastembed" / "__init__.py").write_text("")
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "_MEIPASS", str(home), raising=False)
    monkeypatch.syspath_prepend(str(home))
    monkeypatch.delitem(sys.modules, "fastembed", raising=False)
    assert bundled.extra_bundled("semantic") is True
    assert bundled.damaged("semantic") is True


def test_the_persons_own_whole_copy_mends_it(broken, hub):  # noqa: F811
    _fake_fastembed.snapshot(hub, rev=embedmodels.EMBED_MODELS_BY_REPO[BGE].onnx.revision)
    assert _row("semantic")["damaged"] is False
    assert deps.get_embeddings().embed_text("a note") is not None


def test_search_by_meaning_starts_once_the_files_are_back(broken, hub):  # noqa: F811
    service = deps.get_embeddings()
    assert service.embed_text("a note") is None
    _fake_fastembed.snapshot(hub, rev=embedmodels.EMBED_MODELS_BY_REPO[BGE].onnx.revision)
    assert service.embed_text("a note") is not None
    assert service.last_error is None


def test_fetching_the_missing_files_starts_search_when_they_land(broken, served, hub, monkeypatch):  # noqa: F811
    """No restart and no first search to wait for: the model loads and the notes are read."""
    started = []
    revision = embedmodels.EMBED_MODELS_BY_REPO[BGE].onnx.revision
    monkeypatch.setattr(embedmodels, "can_download", lambda: True)
    monkeypatch.setattr(embedmodels, "fetch", lambda repo, build=None: _fake_fastembed.snapshot(hub, rev=revision))
    monkeypatch.setattr(embedmodels, "_arrival_problem", lambda model: "")
    monkeypatch.setattr(embedmodels, "_spawn_download", lambda model: started.append(model))
    monkeypatch.setattr(settings_apply, "search_by_meaning_switched", lambda on: started.append(on))
    assert served.post("/embedding-models/bge-small/download").json()["started"] is True
    assert served.get("/extras").json()["model_downloading"] is True
    embedmodels._run_download(started.pop())
    assert started == [True]
    assert "is back" in embedmodels.current().step
    after = served.get("/extras").json()
    assert after["model_downloading"] is False
    assert next(row for row in after["extras"] if row["id"] == "semantic")["damaged"] is False


def test_another_models_error_is_its_own(broken):
    deps.get_config().set_preference("embedding_st_model", E5)
    service = deps.get_embeddings()
    assert service.embed_text("a note") is None
    assert "missing or damaged" not in service.last_error


# --- the older speech model -----------------------------------------------------------


def _own_speech_model(monkeypatch, tmp_path, version: str):  # noqa: ANN001, ANN202
    folder = tmp_path / "own-vad"
    folder.mkdir()
    (folder / vad.MODEL_FILE).write_bytes(b"older")
    (folder / extra_downloads.MARKER).write_text(json.dumps({"version": version, "files": [vad.MODEL_FILE]}))
    monkeypatch.setattr(extra_downloads, "folder", lambda extra: folder)
    return folder


def test_a_speech_model_fetched_before_the_update_still_works(app_state, monkeypatch, tmp_path):
    folder = _own_speech_model(monkeypatch, tmp_path, "silero-v5.1.2-6478567")
    assert extras.is_installed(extras.EXTRAS_BY_ID["vad-model"])
    assert vad.model_path() == folder / vad.MODEL_FILE
    extras._forget_footprints()
    assert _row("vad-model")["version"] == "silero-v5.1.2-6478567"


def test_the_one_that_came_with_the_app_is_read_before_an_older_download(shipped, monkeypatch, tmp_path):  # noqa: F811
    _own_speech_model(monkeypatch, tmp_path, "silero-v5.1.2-6478567")
    assert vad.model_path() == shipped / "speech" / vad.MODEL_FILE


def test_any_other_version_is_not_this_model(app_state, monkeypatch, tmp_path):
    _own_speech_model(monkeypatch, tmp_path, "silero-v4.0-0000000")
    assert not extras.is_installed(extras.EXTRAS_BY_ID["vad-model"])
    assert vad.model_path() is None


# --- the saved Hugging Face token -------------------------------------------------------


@pytest.mark.parametrize(("repo", "sent"), [(BGE, False), (E5, "hf_mine")])
def test_the_bundled_models_public_repository_is_never_shown_the_token(monkeypatch, repo, sent):
    """False, not None: None lets the Hub's library find a token on its own."""
    asked = []
    hub_library = types.SimpleNamespace(snapshot_download=lambda **kwargs: asked.append(kwargs["token"]))
    monkeypatch.setitem(sys.modules, "huggingface_hub", hub_library)
    monkeypatch.setattr(embedmodels, "hub_token", lambda: "hf_mine")
    embedmodels.fetch(repo)
    assert asked == [sent]
