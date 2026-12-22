"""Search by meaning and speech detection from the copies that came with the app
(LEDGER 2900): found first, never downloaded, off when the person says off."""

from __future__ import annotations

import pytest

from tessellate.ai import embeddings as embeddings_module
from tessellate.ai import vad
from tessellate.core import bundled, deps, embedmodels, extra_downloads, extras
from tests import _bundled, _fake_fastembed
from tests._fake_fastembed import BGE

E5 = "intfloat/multilingual-e5-small"
PINNED = embedmodels.EMBED_MODELS_BY_REPO[BGE].onnx.revision


@pytest.fixture
def hub(tmp_path, monkeypatch):
    folder = tmp_path / "hub"
    monkeypatch.setenv("HF_HUB_CACHE", str(folder))
    monkeypatch.delenv("TESSELLATE_NO_AUTO_INSTALL", raising=False)
    return folder


@pytest.fixture
def engine(monkeypatch):
    return _fake_fastembed.install(monkeypatch)


@pytest.fixture
def shipped(app_state, tmp_path, monkeypatch, hub, engine):
    """An installed app on its first launch: no cache, no answer, no network."""
    folder = _bundled.lay_out(monkeypatch, tmp_path)
    fetched = []

    def fetch(repo, build=None):  # noqa: ANN001, ANN202
        fetched.append(repo)
        raise OSError("no network")

    monkeypatch.setattr(embedmodels, "fetch", fetch)
    monkeypatch.setattr(extras, "_dispatch", lambda *a, **k: fetched.append("pip"))
    deps.get_config().set_preference("offline_lock", True)
    yield folder
    assert fetched == [], f"downloaded: {fetched}"


@pytest.fixture
def served(shipped, client, monkeypatch):
    """`client` with the real search service behind it, not the suite's fake."""
    monkeypatch.setattr(deps, "_embeddings", embeddings_module.EmbeddingService(deps.get_model_manager(), deps.get_ollama()))
    return client


def _where(engine) -> str:  # noqa: ANN001
    return engine.loads[-1]["path"]


# --- the search model ----------------------------------------------------------


def test_the_first_launch_searches_by_meaning_with_no_yes_and_no_network(shipped, engine):
    service = deps.get_embeddings()
    assert service.embed_text("a note about bread") is not None
    assert _where(engine) == str(shipped / "meaning")
    assert engine.loads[-1]["local_files_only"] is True
    assert service.awaiting_consent is False
    assert service.last_error is None


def test_a_note_saved_on_the_first_launch_gets_its_vector_and_no_question(served, session):
    from sqlalchemy import select

    from tessellate.core.database import EmbeddingRecord

    note = served.post("/entries", json={"content": "a note about bread"}).json()
    deps.get_embeddings().embed_text("warm")
    embeddings_module.backfill_missing(deps.get_embeddings(), deps.get_db().session)
    session.expire_all()
    assert session.scalars(select(EmbeddingRecord.entry_id)).all() == [note["id"]]
    status = served.get("/models/status").json()
    assert status["semantic_offer"] is False
    assert status["semantic_off"] is False


def test_a_no_to_the_old_download_question_does_not_turn_it_off(shipped):
    config = deps.get_config()
    config.set_preference("semantic_auto_install", False)
    config.set_preference("semantic_choice_made", True)
    assert deps.get_embeddings().embed_text("a note") is not None


def test_the_bundled_model_keeps_the_same_name_so_nothing_is_embedded_again(shipped):
    assert deps.get_embeddings().backend_id() == f"fastembed:{BGE}"


def test_a_verified_download_is_used_before_the_bundled_copy(shipped, hub, engine):
    _fake_fastembed.snapshot(hub, rev=PINNED)
    deps.get_embeddings().embed_text("a note")
    assert _where(engine).endswith(PINNED)


def test_an_older_download_gives_way_to_the_bundled_copy(shipped, hub, engine):
    _fake_fastembed.snapshot(hub, rev="0ld")
    deps.get_embeddings().embed_text("a note")
    assert _where(engine) == str(shipped / "meaning")


def test_a_download_that_will_not_open_falls_back_to_the_bundled_copy(shipped, hub, engine, monkeypatch):
    _fake_fastembed.snapshot(hub, rev=PINNED)
    real = engine.__init__

    def init(self, model_name, **kwargs):  # noqa: ANN001, ANN003
        real(self, model_name, **kwargs)
        if "bundled-models" not in kwargs["specific_model_path"]:
            raise OSError("cache incomplete")

    monkeypatch.setattr(engine, "__init__", init)
    assert deps.get_embeddings().embed_text("a note") is not None
    assert _where(engine) == str(shipped / "meaning")


def test_a_person_who_chose_another_model_keeps_it(shipped, engine):
    deps.get_config().set_preference("embedding_st_model", E5)
    service = deps.get_embeddings()
    assert service.st_repo() == E5
    assert service.embed_text("a note") is None
    assert service.awaiting_consent is True
    assert engine.loads == []


def test_a_checkout_with_no_bundled_files_still_waits_for_a_yes(app_state, hub, engine):
    service = deps.get_embeddings()
    assert service.embed_text("a note") is None
    assert service.awaiting_consent is True


# --- turned off ------------------------------------------------------------------


def test_turned_off_means_keywords_with_no_question_and_no_download(served, engine):
    reply = served.post("/extras/semantic/bundled", json={"on": False})
    assert reply.status_code == 200, reply.text
    service = deps.get_embeddings()
    assert service.embed_text("a note") is None
    assert engine.loads == []
    assert "turned off" in service.last_error
    status = served.get("/models/status").json()
    assert status["semantic_offer"] is False
    assert status["semantic_off"] is True
    assert status["builtin_embedding_installed"] is False
    served.post("/extras/semantic/bundled", json={"on": True})
    assert service.embed_text("a note") is not None


def test_turning_it_off_drops_a_loaded_model(served):
    service = deps.get_embeddings()
    assert service.embed_text("one") is not None
    served.post("/extras/semantic/bundled", json={"on": False})
    assert service.embed_text("one") is None
    assert service.is_ready() is False


def test_only_a_bundled_row_can_be_turned_off(app_state, client):
    assert client.post("/extras/semantic/bundled", json={"on": False}).status_code == 400
    assert client.post("/extras/nothing/bundled", json={"on": False}).status_code == 400
    assert deps.get_config().get_preference("bundled_off", []) == []


def test_off_is_this_computers_own_answer(app_state):
    from tessellate.core import backup_bundle

    assert "bundled_off" in backup_bundle.KEPT_ON_RESTORE


# --- the models list -------------------------------------------------------------


def _row(repo: str = BGE) -> dict:
    return next(row for row in embedmodels.catalogue() if row["model"] == repo)


def test_the_models_list_says_it_comes_with_the_app(shipped):
    row = _row()
    assert row["bundled"] is True and row["downloaded"] is True and row["state"] == "ready"
    assert row["own_copy"] is False
    assert _row(E5)["bundled"] is False


def test_the_bundled_model_cannot_be_uninstalled(shipped):
    done, message = embedmodels.remove("bge-small")
    assert not done and "comes with the app" in message
    assert (shipped / "meaning" / "model_optimized.onnx").is_file()


def test_the_persons_own_copy_can_go_while_search_uses_the_model(shipped, hub):
    root = _fake_fastembed.snapshot(hub, rev=PINNED)
    assert _row()["own_copy"] is True
    done, message = embedmodels.remove("bge-small")
    assert done, message
    assert "came with the app" in message
    assert not root.exists() and embedmodels.is_downloaded(BGE)


def test_a_download_that_lands_nothing_is_not_passed_by_the_bundled_copy(shipped):
    assert "arrived without" in embedmodels._arrival_problem(embedmodels.EMBED_MODELS_BY_ID["bge-small"])


# --- speech detection --------------------------------------------------------------


def test_speech_detection_reads_the_bundled_model(shipped):
    assert vad.available() is True
    assert vad.model_path() == shipped / "speech" / "silero_vad.onnx"


def test_the_persons_own_speech_model_is_read_first(shipped, monkeypatch, tmp_path):
    monkeypatch.setattr(extras, "download_ready", lambda extra_id: tmp_path / extra_id)
    assert vad.model_path() == tmp_path / "vad-model" / "silero_vad.onnx"


@pytest.mark.parametrize("extra_id", ["vad", "vad-model"])
def test_speech_detection_can_be_turned_off(shipped, client, extra_id):
    client.post(f"/extras/{extra_id}/bundled", json={"on": False})
    assert vad.available() is False


# --- the Packages rows ----------------------------------------------------------------


def _extra(extra_id: str) -> dict:
    return next(row for row in extras.status() if row["id"] == extra_id)


@pytest.mark.parametrize("extra_id", bundled.EXTRA_IDS)
def test_a_bundled_row_says_so_with_its_size_and_licence(shipped, extra_id):
    row = _extra(extra_id)
    assert row["bundled"] is True and row["installed"] is True and row["off"] is False
    assert row["licence"] and row["version"]
    assert row["own_copy"] is False and row["removable"] is False


def test_the_search_row_weighs_its_model(shipped):
    assert _extra("semantic")["disk_bytes"] >= bundled.pins()["bge-small"].size
    assert _extra("vad-model")["disk_bytes"] == bundled.pins()["silero-vad"].size


def test_a_bundled_row_is_not_uninstalled_but_can_be_turned_off(shipped):
    started, message = extras.remove("vad-model")
    assert not started and "Turn it off" in message
    started, message = extras.remove("semantic")
    assert not started and "Turn it off" in message


def test_installing_a_row_that_is_off_says_to_turn_it_on(shipped, client):
    client.post("/extras/semantic/bundled", json={"on": False})
    assert _extra("semantic")["off"] is True and _extra("semantic")["installed"] is False
    started, message = extras.start("semantic")
    assert not started and "Turn it on" in message


def test_the_engine_is_updated_with_the_app(shipped):
    started, message = extras.start("semantic", reinstall=True)
    assert not started and "with the app" in message


def test_the_storage_bar_counts_what_the_person_added(shipped):
    before = extras.installed_bytes()
    assert before < bundled.pins()["bge-small"].size


def test_a_checkout_shows_the_rows_as_before(app_state):
    for extra_id in bundled.EXTRA_IDS:
        row = _extra(extra_id)
        assert row["bundled"] is False and row["off"] is False


def test_an_own_speech_model_can_be_removed_and_the_bundled_one_takes_over(shipped, monkeypatch):
    extra = extras.EXTRAS_BY_ID["vad-model"]
    folder = extra_downloads.folder(extra)
    folder.mkdir(parents=True)
    (folder / "silero_vad.onnx").write_bytes(b"own")
    assert _extra("vad-model")["own_copy"] is True and _extra("vad-model")["removable"] is True
    monkeypatch.setattr(extras, "_dispatch", lambda func, *args, name="": func(*args))
    started, message = extras.remove("vad-model")
    assert started, message
    assert not folder.exists()
    assert _extra("vad-model")["installed"] is True
