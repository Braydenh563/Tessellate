"""Check for a newer version of what came with the app (LEDGER 2900): only when
pressed, never under the Offline lock, and only the files the project's own pins
name, checked against their hashes before the app reads them."""

from __future__ import annotations

import copy
import hashlib
import io
import json
import urllib.error

import pytest

from tessellate.ai import embeddings as embeddings_module
from tessellate.ai import vad
from tessellate.core import bundled, bundled_updates, deps, embedmodels, extra_downloads, extras
from tests import _bundled, _fake_fastembed
from tests._fake_fastembed import BGE

NEW_COMMIT = "b" * 40
SPEECH = b"a newer speech model"
LATER = "2027-01-04"


def _shipped_json() -> dict:
    return json.loads(bundled.PINS_FILE.read_text(encoding="utf-8"))


def _zeros_sha(size: int) -> str:
    digest = hashlib.sha256()
    block = bytes(1024 * 1024)
    while size:
        step = min(size, len(block))
        digest.update(block[:step])
        size -= step
    return digest.hexdigest()


def _model(pins: dict, pin_id: str) -> dict:
    return next(model for model in pins["models"] if model["id"] == pin_id)


class Published:
    """The project's pins file as the network would answer it, and the speech file."""

    def __init__(self) -> None:
        self.pins = _shipped_json()
        self.raw: bytes | None = None
        self.asked: list[str] = []
        self.files = {"silero_vad.onnx": SPEECH}

    def newer_speech(self) -> dict:
        model = _model(self.pins, "silero-vad")
        model.update(revision=NEW_COMMIT, version="v6.4", pinned_on=LATER)
        model["files"][0].update(size=len(SPEECH), sha256=hashlib.sha256(SPEECH).hexdigest())
        return model

    def newer_search(self) -> dict:
        model = _model(self.pins, "bge-small")
        model.update(revision=NEW_COMMIT, pinned_on=LATER)
        for item in model["files"]:
            item["sha256"] = _zeros_sha(item["size"])
        return model

    def open(self, url: str, _seconds: float = 60):  # noqa: ANN201
        self.asked.append(url)
        name = url.rsplit("/", 1)[-1]
        if name == "bundled_pins.json":
            return io.BytesIO(self.raw if self.raw is not None else json.dumps(self.pins).encode())
        return io.BytesIO(self.files[name])


@pytest.fixture
def network(monkeypatch):
    published = Published()
    monkeypatch.setattr(extra_downloads, "_open_url", published.open)
    return published


@pytest.fixture
def app(app_state, tmp_path, monkeypatch, client, network):
    """A packaged app with its models in the bundle; installs run where they are asked."""
    monkeypatch.setenv("HF_HUB_CACHE", str(tmp_path / "hub"))
    monkeypatch.setattr(extras, "_dispatch", lambda func, *args, name="": func(*args))
    monkeypatch.setattr(embedmodels, "_spawn_download", embedmodels._run_download)
    _fake_fastembed.install(monkeypatch)
    folder = _bundled.lay_out(monkeypatch, tmp_path)
    monkeypatch.setattr(deps, "_embeddings", embeddings_module.EmbeddingService(deps.get_model_manager(), deps.get_ollama()))
    client.shipped = folder
    return client


def _hub_writes(monkeypatch, *, spoil: str = "") -> list[str]:
    """`embedmodels.fetch` without the network: the pinned files, as zeros."""
    revisions: list[str] = []

    def fetch(repo, build=None):  # noqa: ANN001, ANN202
        revisions.append(build.revision)
        snapshot = embedmodels.model_folder(repo) / "snapshots" / build.revision
        snapshot.mkdir(parents=True, exist_ok=True)
        for item in bundled.pins()["bge-small"].files:
            with (snapshot / item.name).open("wb") as handle:
                handle.truncate(item.size)
                if item.name == spoil:
                    handle.write(b"not the pinned bytes")

    monkeypatch.setattr(embedmodels, "fetch", fetch)
    return revisions


def _check(app, extra_id: str) -> dict:
    answer = app.get(f"/extras/{extra_id}/newer")
    assert answer.status_code == 200, answer.text
    return answer.json()


# --- asking -------------------------------------------------------------------


@pytest.mark.parametrize("extra_id", ["semantic", "vad", "vad-model"])
def test_the_same_pins_mean_nothing_newer(app, network, extra_id):
    answer = _check(app, extra_id)
    assert answer["newer"] == ""
    assert "newest" in answer["message"]
    assert network.asked == [bundled_updates.PINS_URL]


def test_nothing_is_asked_before_the_button_is_pressed(app, network):
    app.get("/extras")
    app.get("/embedding-models")
    assert network.asked == []


def test_a_newer_pin_is_offered_with_its_size_and_source(app, network):
    network.newer_search()
    answer = _check(app, "semantic")
    assert answer["newer"] == "model"
    assert "67 MB" in answer["message"] and "huggingface.co" in answer["message"]


def test_an_older_pin_is_not_newer(app, network):
    """A copy of the app newer than the project's main branch is left alone."""
    network.newer_speech()["pinned_on"] = "2026-01-01"
    assert _check(app, "vad-model")["newer"] == ""


def test_a_newer_engine_arrives_with_the_app(app, network):
    network.pins["runtime"].update(onnxruntime="1.40.0", pinned_on=LATER)
    answer = _check(app, "vad")
    assert answer["newer"] == "app"
    assert "1.40.0" in answer["message"] and "Update Tessellate" in answer["message"]


def test_pins_this_version_cannot_read_ask_for_an_app_update(app, network):
    network.pins["format"] = 2
    answer = _check(app, "vad-model")
    assert answer["newer"] == "app"


def test_the_offline_lock_refuses_and_nothing_is_asked(app, network):
    deps.get_config().set_preference("offline_lock", True)
    from tessellate.core import egress

    egress.set_offline_lock(True)
    try:
        for method, path in (("GET", "/extras/semantic/newer"), ("POST", "/extras/semantic/newer")):
            answer = app.request(method, path)
            assert answer.status_code == 409
            assert "Offline lock is on" in answer.json()["detail"]
    finally:
        egress.set_offline_lock(False)
    assert network.asked == []


@pytest.mark.parametrize("raw", [b"<html>", b"[]", b'{"format": 1}', b"x" * 200_000])
def test_an_answer_that_is_not_pins_is_a_plain_sentence(app, network, raw):
    network.raw = raw
    answer = app.get("/extras/vad-model/newer")
    assert answer.status_code == 502
    assert "Couldn't read" in answer.json()["detail"]


def test_no_connection_is_a_plain_sentence(app, monkeypatch):
    def down(url, _seconds):  # noqa: ANN001, ANN202
        raise urllib.error.URLError("no route")

    monkeypatch.setattr(extra_downloads, "_open_url", down)
    answer = app.get("/extras/vad-model/newer")
    assert answer.status_code == 502
    assert "no route" not in answer.json()["detail"]


def test_a_package_that_did_not_come_with_the_app_has_no_check(app, network):
    assert app.get("/extras/voice/newer").status_code == 400
    assert network.asked == []


@pytest.mark.parametrize(
    "change",
    [
        {"source": "someone/else"},
        {"host": "github", "source": "snakers4/other"},
        {"folder": "meaning"},
    ],
)
def test_a_pin_that_points_somewhere_else_is_refused(app, network, change):
    """The pins file is not signed, so it can move a model forward but never
    change where the model comes from."""
    network.newer_speech().update(change)
    assert app.get("/extras/vad-model/newer").status_code == 502


def test_a_pin_with_other_files_needs_a_newer_app(app, network):
    model = network.newer_speech()
    model["files"].append({**copy.deepcopy(model["files"][0]), "name": "more.onnx"})
    assert _check(app, "vad-model")["newer"] == "app"


# --- taking it ----------------------------------------------------------------


def test_the_newer_speech_model_is_fetched_checked_and_used(app, network):
    network.newer_speech()
    started = app.post("/extras/vad-model/newer").json()
    assert started["started"] is True, started
    assert vad.model_path().read_bytes() == SPEECH
    row = next(row for row in app.get("/extras").json()["extras"] if row["id"] == "vad-model")
    assert row["version"] == "v6.4" and row["own_copy"] is True
    assert _check(app, "vad-model")["newer"] == ""


def test_a_speech_model_with_the_wrong_hash_is_not_used(app, network):
    network.newer_speech()
    network.files["silero_vad.onnx"] = b"b" * len(SPEECH)
    app.post("/extras/vad-model/newer")
    assert extras.current().outcome == "failed"
    assert vad.model_path() == app.shipped / "speech" / "silero_vad.onnx"
    assert _check(app, "vad-model")["newer"] == "model"


def test_removing_the_newer_copy_goes_back_to_the_bundled_one(app, network):
    network.newer_speech()
    app.post("/extras/vad-model/newer")
    app.post("/extras/vad-model/uninstall")
    assert vad.model_path() == app.shipped / "speech" / "silero_vad.onnx"
    assert _check(app, "vad-model")["newer"] == "model"


def test_a_reinstall_fetches_the_version_in_use(app, network):
    network.newer_speech()
    app.post("/extras/vad-model/newer")
    extras.start("vad-model", reinstall=True)
    assert extras.current().outcome == "completed"
    assert vad.model_path().read_bytes() == SPEECH


def test_the_newer_search_model_is_fetched_checked_and_loaded(app, network, monkeypatch):
    network.newer_search()
    revisions = _hub_writes(monkeypatch)
    service = deps.get_embeddings()
    service._embed_builtin("before")
    assert app.post("/extras/semantic/newer").json()["started"] is True
    assert embedmodels.current().outcome == "completed", embedmodels.current().step
    assert revisions == [NEW_COMMIT]
    assert embedmodels.snapshot_path(BGE).name == NEW_COMMIT
    assert service._st_model is None, "the old copy is still loaded"
    assert _check(app, "semantic")["newer"] == ""


@pytest.mark.parametrize("spoil", ["model_optimized.onnx", "tokenizer.json"])
def test_a_search_model_with_a_wrong_file_is_not_used(app, network, monkeypatch, spoil):
    network.newer_search()
    _hub_writes(monkeypatch, spoil=spoil)
    app.post("/extras/semantic/newer")
    assert embedmodels.current().outcome == "failed"
    assert embedmodels.snapshot_path(BGE) == app.shipped / "meaning"
    assert _check(app, "semantic")["newer"] == "model"


def test_an_app_update_with_a_later_pin_wins(app, network, monkeypatch):
    network.newer_speech()
    app.post("/extras/vad-model/newer")
    pins = _shipped_json()
    _model(pins, "silero-vad").update(pinned_on="2027-02-01", revision="c" * 40, version="v6.5")
    later = bundled.parse_pins(pins)
    monkeypatch.setattr(bundled, "pins", lambda: later)
    assert vad.model_path() == app.shipped / "speech" / "silero_vad.onnx"


def test_a_spoiled_record_is_ignored(app):
    (deps.get_config().data_dir / bundled.UPDATES_FILE).write_text('{"models": [{"id": "bge-small"}]}', encoding="utf-8")
    assert bundled.adopted("bge-small") is None
    assert embedmodels.snapshot_path(BGE) == app.shipped / "meaning"


def test_nothing_newer_means_nothing_is_fetched(app, network):
    answer = app.post("/extras/vad-model/newer").json()
    assert answer["started"] is False
    assert network.asked == [bundled_updates.PINS_URL]
