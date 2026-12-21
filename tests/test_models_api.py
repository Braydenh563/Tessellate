"""The Model Manager endpoints, fully offline via fakes."""

from __future__ import annotations

import time
from pathlib import Path

import pytest

from sqlalchemy import select

from tessellate.ai.embeddings import EmbeddingService
from tessellate.core import deps
from tessellate.core.database import EmbeddingRecord
from tests.fakes import FakeOllama
from tests._app_js import frontend_text


def _wait_for(client, check, timeout: float = 5.0) -> dict:
    """Poll /models/status until `check(status)` is true (background jobs)."""
    deadline = time.time() + timeout
    while time.time() < deadline:
        body = client.get("/models/status").json()
        if check(body):
            return body
        time.sleep(0.05)
    raise AssertionError("timed out waiting for background job")


@pytest.fixture()
def route_waits(monkeypatch):
    """The longest each wait in `routes_models` may last, from its own timeouts
    (L-general-70): a poll's budget is the sum the code allows itself, not how
    long a loaded runner took. The fakes behind them are held on events."""
    import threading

    from tessellate.api import routes_models

    allowed: list[float] = []

    class Event(threading.Event):
        def wait(self, timeout=None):  # noqa: ANN001, ANN202
            allowed.append(float("inf") if timeout is None else timeout)
            return super().wait(timeout)

    class Threading:
        def __getattr__(self, name):  # noqa: ANN001, ANN204
            return Event if name == "Event" else getattr(threading, name)

    monkeypatch.setattr(routes_models, "threading", Threading())
    return allowed


def test_status_with_all_ai_down(client):
    body = client.get("/models/status").json()
    assert body["ollama_running"] is False
    assert body["installed_models"] == []
    assert body["chat_model"] == "llama3.2"
    assert body["chat_model_installed"] is None  # unknown while Ollama is off
    assert body["embedding_backend"] == "fastembed"
    assert body["embedding_ready"] is False
    assert body["pulls"] == {}


def test_suggested_catalog(client):
    body = client.get("/models/suggested").json()
    assert "llama3.2" in [m["name"] for m in body["text"]]
    assert "nomic-embed-text" in [m["name"] for m in body["embedding"]]


# --- the status pill: warming vs failed -----------------------------------------


def test_status_reports_embedding_error(client):
    body = client.get("/models/status").json()
    assert "embedding_warming" in body
    assert "embedding_error" in body


def test_embedding_failure_is_recorded_not_swallowed(app_state, monkeypatch):
    # Force the model load to fail deterministically. An offline machine
    # fails because the model isn't cached, but a networked CI runner would
    # download the real model and succeed, which isn't what this test is
    # about. We're checking that a genuine failure is RECORDED (last_error)
    # and not swallowed into a forever "warming up…" state (user-reported bug).
    service = EmbeddingService(deps.get_model_manager(), FakeOllama(running=False))

    def boom():
        raise RuntimeError("no embedding model available (forced for test)")

    monkeypatch.setattr(service, "_load_builtin_model", boom)
    assert service.embed_text("hello") is None
    assert service.last_error is not None
    assert service.is_ready() is False


def test_set_chat_model_requires_installed(ai_client):
    denied = ai_client.post("/models/chat-model", json={"name": "qwen2.5:3b"})
    assert denied.status_code == 400

    ok = ai_client.post("/models/chat-model", json={"name": "llama3.2"})
    assert ok.status_code == 200
    assert deps.get_config().get_preference("chat_model") == "llama3.2"


def test_set_chat_model_needs_ollama(client):
    response = client.post("/models/chat-model", json={"name": "llama3.2"})
    assert response.status_code == 409


def test_pull_streams_progress_to_status(ai_client, fake_ollama):
    response = ai_client.post("/models/pull", json={"name": "nomic-embed-text"})
    assert response.status_code == 200

    body = _wait_for(
        ai_client, lambda b: b["pulls"].get("nomic-embed-text", {}).get("status") == "success"
    )
    job = body["pulls"]["nomic-embed-text"]
    assert job["total"] == 1_000 and job["done"] == 1_000
    # The fake now reports it installed, like real Ollama would. Waited for, not read from the
    # "success" poll alone: on a busy runner that poll's list can predate the download, and the
    # polls after it now ask again (`_installed_after_pulls`; CI on PR 216, 3.11). The intent,
    # the finished download is listed as installed, is unchanged.
    _wait_for(ai_client, lambda b: any(m["name"] == "nomic-embed-text" for m in b["installed_models"]))


def test_switch_embedding_backend_reindexes_everything(ai_client, fake_embeddings):
    ai_client.post("/entries", json={"content": "a funny scarecrow joke"})
    ai_client.post("/entries", json={"content": "buy milk and eggs"})

    response = ai_client.post(
        "/models/embedding-backend",
        json={"backend": "ollama", "model": "nomic-embed-text"},
    )
    assert response.status_code == 200

    # Through the model switch since INBOX 700 (`core/embedswitch.py`): the
    # new set is staged beside the old and swapped in, then the setting saved.
    from tessellate.core import embedswitch

    deadline = time.monotonic() + 10
    while embedswitch.status()["running"] and time.monotonic() < deadline:
        time.sleep(0.05)
    assert embedswitch.status()["outcome"] == "completed", embedswitch.status()

    config = deps.get_config()
    assert config.get_preference("embedding_backend") == "ollama"
    assert config.get_preference("embedding_model") == "nomic-embed-text"

    # Every entry got a fresh vector from the (fake) active backend.
    session = deps.get_db().session()
    try:
        records = list(session.scalars(select(EmbeddingRecord)))
        assert len(records) == 2
        assert {r.model_version for r in records} == {"fake:keywords-v1"}
    finally:
        session.close()


def test_embedding_switch_requires_model_for_ollama(ai_client):
    response = ai_client.post("/models/embedding-backend", json={"backend": "ollama"})
    assert response.status_code == 400


# --- the utility model (separate from the chat model, for cheap background jobs) --


def _save(client, content, **extra):
    response = client.post("/entries", json={"content": content, **extra})
    assert response.status_code == 201
    return response.json()


def test_utility_model_defaults_to_chat_model(app_state):
    manager = deps.get_model_manager()
    assert manager.utility_model() == manager.chat_model()
    manager.set_utility_model("phi3.5")
    assert manager.utility_model() == "phi3.5"
    manager.set_utility_model("")  # back to "same as chat"
    assert manager.utility_model() == manager.chat_model()


def test_status_reports_utility_model(client):
    body = client.get("/models/status").json()
    assert "utility_model" in body
    assert body["utility_model"] == ""  # unset by default


def test_set_utility_model_offline_still_saves(client):
    # Ollama unavailable in this fixture, an empty name always applies.
    response = client.post("/models/utility-model", json={"name": ""})
    assert response.status_code == 200


def test_digest_uses_utility_model(ai_client, fake_ollama):
    deps.get_model_manager().set_utility_model("phi3.5")
    _save(ai_client, "a funny scarecrow joke")
    ai_client.post("/insights/digest")
    # The last chat call went to the utility model, not the chat model.
    assert fake_ollama.chat_models[-1] == "phi3.5"


# --- vision model (auto-detect or explicit) ---------------------------------


def test_vision_model_defaults_to_auto(app_state):
    manager = deps.get_model_manager()
    assert manager.vision_model() == ""


def test_resolve_vision_model_explicit_choice_wins(app_state, fake_ollama):
    manager = deps.get_model_manager()
    manager.set_vision_model("llama3.2-vision")
    # Wins even though nothing installed declares "vision", the same trust
    # chat_model() already extends an unverified explicit choice.
    assert manager.resolve_vision_model(fake_ollama) == "llama3.2-vision"


def test_resolve_vision_model_auto_detects_from_capabilities(app_state, fake_ollama):
    manager = deps.get_model_manager()
    fake_ollama.capabilities_declared = ["vision", "tools"]
    assert manager.resolve_vision_model(fake_ollama) == fake_ollama.installed[0]["name"]


def test_resolve_vision_model_is_none_when_nothing_declares_it(app_state, fake_ollama):
    manager = deps.get_model_manager()
    fake_ollama.capabilities_declared = ["tools"]  # no vision
    assert manager.resolve_vision_model(fake_ollama) is None


def test_status_reports_vision_model(client):
    body = client.get("/models/status").json()
    assert body["vision_model"] == ""
    assert body["vision_model_resolved"] is None  # Ollama not running (client fixture)


def test_set_vision_model_offline_still_saves(client):
    response = client.post("/models/vision-model", json={"name": ""})
    assert response.status_code == 200


def test_set_vision_model_rejects_a_name_not_installed(ai_client):
    response = ai_client.post("/models/vision-model", json={"name": "not-a-real-model"})
    assert response.status_code == 400


def test_set_vision_model_persists(ai_client):
    ai_client.post("/models/vision-model", json={"name": "llama3.2"})
    assert deps.get_model_manager().vision_model() == "llama3.2"
    body = ai_client.get("/models/status").json()
    assert body["vision_model"] == "llama3.2"


# --- rebuilding the search index on demand ---------------------------------------
#
# Until this endpoint existed the *only* way to re-embed a notebook was to
# switch embedding backend and switch back: `set_embedding_backend` starts a
# re-index because it has to (vectors from two models cannot be compared), and
# that side effect was the whole mechanism.
#
# A stale index is not always the user's doing, though. `embedding_text`, what
# a vector is actually built from, has changed in this app to include a note's
# category, tags and attachment text, so vectors written before that encode
# less than the same note would today. Reported directly: "I have a whole
# category called hobbies but basically none came up in the semantic search."


def test_a_rebuild_can_be_asked_for_directly(ai_client, fake_embeddings):
    ai_client.post("/entries", json={"content": "seraphine and warwick", "category": "Hobbies"})
    ai_client.post("/entries", json={"content": "buy milk and eggs"})

    response = ai_client.post("/models/reindex")
    assert response.status_code == 200
    assert response.json()["reindex_started"] is True

    _wait_for(ai_client, lambda b: (b["reindex"] or {}).get("status") == "success")

    session = deps.get_db().session()
    try:
        records = list(session.scalars(select(EmbeddingRecord)))
        assert len(records) == 2
        assert {r.model_version for r in records} == {"fake:keywords-v1"}
    finally:
        session.close()


def test_a_rebuild_also_rebuilds_the_keyword_index(ai_client, fake_embeddings):
    """The keyword index (`search_index`) was built once, at the startup that
    created its table, and never again: after a restore, an import or a bug
    there was no way to ask for it. "Rebuild search index" now rebuilds both
    halves of search, in the job it already ran, and `/search/stats` says
    when and with how many rows."""
    from sqlalchemy import text as sa_text

    ai_client.post("/entries", json={"content": "the lighthouse keeper's log"})
    session = deps.get_db().session()
    try:
        # A drifted index: one row taken out behind the flush hook's back,
        # and one row for a note that does not exist.
        from tessellate.search import index, index_store

        connection = session.connection()
        notes = [r for (r,) in session.execute(sa_text("SELECT rowid FROM search_docs WHERE kind = 'note'"))]
        index_store.delete(connection, notes)
        ghost = index._rowid(index.source_for("notes"), 999999)
        index_store.insert(
            connection, ghost, title="ghost", body="ghost", tags="", kind="note", ref_id=999999,
            source="notes", space="default", flags="", written="", entry_text=None,
        )
        session.commit()
    finally:
        session.close()
    response = ai_client.post("/models/reindex")
    assert response.status_code == 200
    _wait_for(ai_client, lambda b: (b["reindex"] or {}).get("status") == "success")
    stats = ai_client.get("/search/stats").json()
    assert stats["index"]["note"] == 1
    assert stats["last_rebuild"]["rows"]["note"] == 1
    assert stats["last_rebuild"]["at"]


def test_a_rebuild_does_not_change_which_backend_is_in_use(ai_client, fake_embeddings):
    """It re-embeds with the *current* backend. A rebuild that quietly moved
    the user to a different one would be a settings change wearing a
    maintenance button's clothes."""
    config = deps.get_config()
    before = (
        config.get_preference("embedding_backend"),
        config.get_preference("embedding_model"),
    )
    ai_client.post("/entries", json={"content": "something to embed"})
    response = ai_client.post("/models/reindex")
    assert response.status_code == 200
    _wait_for(ai_client, lambda b: (b["reindex"] or {}).get("status") == "success")
    assert (
        config.get_preference("embedding_backend"),
        config.get_preference("embedding_model"),
    ) == before


def test_a_second_rebuild_while_one_runs_is_refused(ai_client, fake_embeddings, monkeypatch):
    """409, not a second thread racing the first over the same rows."""
    monkeypatch.setattr(
        "tessellate.api.routes_models.jobs.reindex_status",
        lambda: {"status": "running", "done": 1, "total": 9},
    )
    response = ai_client.post("/models/reindex")
    assert response.status_code == 409
    assert "already running" in response.json()["detail"]


def test_status_names_the_model_an_openai_server_actually_runs(client, monkeypatch):
    """Owner, packaged app: the chat header said llama3.2, not installed,
    while the server's own loaded model answered. On an OpenAI-dialect
    server the loaded model is what runs; report it."""
    from tessellate.core import deps

    config = deps.get_config()
    config.set_preference("llm_provider", "openai")
    ollama = deps.get_ollama()
    monkeypatch.setattr(ollama, "list_models", lambda: [{"name": "qwen3.5-4b-q4.gguf", "size": 1}])
    body = client.get("/models/status").json()
    assert body["chat_model_installed"] is False
    #: Named by its file, as the answer badge names it (`served_name`, deep audit 1212 ai row 14).
    assert body["chat_model_effective"] == "qwen3.5-4b-q4"


def test_status_and_the_answer_badge_name_the_same_model(client, monkeypatch):
    """Deep audit 1212 ai row 14: two listed, none chosen: the badge said the
    configured name and the header the first listed."""
    from tessellate.core import deps

    config = deps.get_config()
    config.set_preference("llm_provider", "openai")
    ollama = deps.get_ollama()
    listed = [{"name": "fake-small", "size": 1}, {"name": "fake-large", "size": 1}]
    monkeypatch.setattr(ollama, "list_models", lambda: listed)
    body = client.get("/models/status").json()
    assert body["chat_model_effective"] == deps.get_model_manager().served_chat_model(ollama)


# --- INBOX 277: what the utility role resolves to, and why ------------------
#
# A role can say one model and run another: the utility preference ships
# empty, and smart model routing off sends every background job to the chat
# model whatever the preference says. Settings used to show only the stored
# name, so a person who picked a small model and then turned routing off was
# told something untrue about their own notebook. The status poll now reports
# the resolved name and the reason, from the one function that decides it.


def test_status_reports_the_utility_model_it_resolves_to(client):
    body = client.get("/models/status").json()
    assert body["utility_model_resolved"] == body["chat_model"]
    assert body["utility_model_reason"] == "unset"


def test_status_says_a_chosen_utility_model_is_the_one_in_use(client):
    deps.get_model_manager().set_utility_model("phi3.5")
    body = client.get("/models/status").json()
    assert body["utility_model"] == "phi3.5"
    assert body["utility_model_resolved"] == "phi3.5"
    assert body["utility_model_reason"] == "chosen"


def test_status_says_routing_off_sends_background_jobs_to_chat(client):
    manager = deps.get_model_manager()
    manager.set_utility_model("phi3.5")
    manager._config.set_preference("smart_model_routing_enabled", False)
    body = client.get("/models/status").json()
    # The stored choice is still reported (the picker shows it), and the
    # resolved name says what actually runs.
    assert body["utility_model"] == "phi3.5"
    assert body["utility_model_resolved"] == body["chat_model"]
    assert body["utility_model_reason"] == "routing_off"


def test_resolution_agrees_with_the_getter_in_every_case(app_state):
    manager = deps.get_model_manager()
    for chosen in ("", "phi3.5"):
        for routing in (True, False):
            manager.set_utility_model(chosen)
            manager._config.set_preference("smart_model_routing_enabled", routing)
            model, _reason = manager.utility_resolution()
            assert model == manager.utility_model()


def test_status_never_waits_on_a_capability_probe(client, monkeypatch):
    """The owner's log: `GET /models/status: signal timed out` twice in the
    first minute after a start. The poll resolved the vision model by asking
    each installed model its capabilities in turn, up to 5s a model, inside
    an 8s browser budget. It now answers from the cache and asks in the
    background, so a slow `/api/show` costs the poll nothing and the next
    poll has the answer."""
    import threading
    import time

    from tessellate.ai.ollama_client import OllamaClient
    from tessellate.core import deps

    ollama = OllamaClient("http://127.0.0.1:9")
    monkeypatch.setattr(deps, "get_ollama", lambda: ollama)
    installed = [{"name": f"model-{i}", "size": 1} for i in range(4)]
    monkeypatch.setattr(ollama, "list_models", lambda: installed)
    asked = threading.Event()
    release = threading.Event()

    shown = threading.Event()

    def slow_show(model):
        asked.set()
        # Blocks until the test lets it go (or a minute passes): a status
        # call that waited on this probe returns only after the hold ends.
        release.wait(60)
        shown.set()
        ollama._shown[model] = {"capabilities": ["vision"] if model == "model-2" else ["completion"]}
        return ollama._shown[model]

    monkeypatch.setattr(ollama, "show", slow_show)
    body = client.get("/models/status").json()
    # Held by an event, not timed (L-general-70): the probe had not finished
    # when the poll answered, so the poll did not wait on it.
    assert not shown.is_set()
    assert not release.is_set()
    assert body["ollama_running"] is True
    assert body["vision_model_resolved"] is None  # unknown yet, not waited for
    assert asked.wait(5)
    release.set()
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline and len(ollama._shown) < 4:
        time.sleep(0.05)
    assert client.get("/models/status").json()["vision_model_resolved"] == "model-2"


def test_warm_filing_is_served_where_the_page_asks_for_it(client):
    # The page posts to /models/warm-filing once it is unlocked (app.js). The
    # router already carries the /models prefix; a path repeating it served
    # the route at /models/models/warm-filing, and every tab's load logged a
    # 405 that failed the E2E smoke suite.
    #: The answer now also says whether a warm-up was queued (deep audit 1212 harness row 14).
    answer = client.post("/models/warm-filing").json()
    assert answer["status"] == "ok"


def test_warm_filing_says_no_warm_up_with_no_model(client, monkeypatch):
    from tessellate.core import deps

    monkeypatch.setattr(deps.get_ollama(), "is_running", lambda: False)
    answer = client.post("/models/warm-filing").json()
    assert answer == {"status": "ok", "warming": False}


@pytest.mark.parametrize("path", ["/models/chat-model", "/models/utility-model", "/models/vision-model", "/models/ocr-model", "/models/pull"])
def test_a_huge_model_name_is_refused_and_never_echoed(client, path):
    """Deep audit 1212 harness row 15: a 300k-character name came back whole in the 400."""
    name = "x" * 300_000
    r = client.post(path, json={"name": name})
    assert r.status_code == 422 and name[:1000] not in r.text, (r.status_code, len(r.text))


def test_a_launch_with_no_waiting_notes_queues_no_filing_row(client, monkeypatch):
    # Every page load queued the stand-in retry as a "Filing a note" job even
    # on an empty notebook, so the bell and Activity said a note was being
    # filed when there was none (scan 2026-10-11).
    from tessellate.core import jobs

    queued: list[str] = []
    monkeypatch.setattr(jobs, "enqueue", lambda kind, *a, **k: queued.append(kind))
    monkeypatch.setattr(deps.get_ollama().__class__, "is_running", lambda self: True, raising=False)
    client.post("/models/warm-filing")
    assert queued == ["warm-filing"]


def test_a_launch_with_no_model_running_does_not_queue_a_warm_up_row(client, monkeypatch):
    # "Warming up the filing model" showed in the bell and Activity on every
    # launch of a notebook with no model, for a job that returned at once.
    from tessellate.core import jobs

    queued: list[str] = []
    monkeypatch.setattr(jobs, "enqueue", lambda kind, *a, **k: queued.append(kind))
    monkeypatch.setattr(deps.get_ollama().__class__, "is_running", lambda self: False, raising=False)
    client.post("/models/warm-filing")
    assert queued == []


def test_a_launch_with_a_stand_in_note_retries_its_filing(client, monkeypatch):
    from tessellate.core import jobs

    queued: list[str] = []
    monkeypatch.setattr(jobs, "enqueue", lambda kind, *a, **k: queued.append(kind))
    from tessellate.entry import filing_retry

    monkeypatch.setattr(filing_retry, "stand_ins_waiting", lambda: 2)
    monkeypatch.setattr(deps.get_ollama().__class__, "is_running", lambda self: True, raising=False)
    client.post("/models/warm-filing")
    assert queued == ["warm-filing", "file-entry"]


def test_status_serves_the_last_answer_while_the_runner_is_slow(client, monkeypatch, route_waits):
    """`GET /models/status: signal timed out` again, with the capability probe
    already off the request path: what is left is the poll waiting on the
    runner's own model list (up to 5s on Ollama, two 5s tries on an
    OpenAI-dialect server, against the browser's 8s). A runner busy loading a
    model answers late, and that is the runner's state, not the poll's to wait
    for: with an answer already known, the poll gives the refresh a short
    budget, then serves what it last knew and lets the refresh finish."""
    import threading
    import time

    from tessellate.ai.ollama_client import OllamaClient
    from tessellate.api import routes_models
    from tessellate.core import deps

    ollama = OllamaClient("http://127.0.0.1:9")
    monkeypatch.setattr(deps, "get_ollama", lambda: ollama)
    monkeypatch.setattr(routes_models, "INSTALLED_REFRESH_BUDGET", 0.3)
    release = threading.Event()
    calls: list[int] = []
    answers = [{"name": "model-a", "size": 1}]

    def list_models():
        calls.append(1)
        if len(calls) > 1:
            release.wait(30)
        return list(answers)

    monkeypatch.setattr(ollama, "list_models", list_models)
    first = client.get("/models/status").json()
    assert [m["name"] for m in first["installed_models"]] == ["model-a"]  # nothing known yet: it waits
    answers[:] = [{"name": "model-b", "size": 1}]
    before = len(route_waits)
    slow = client.get("/models/status").json()
    assert sum(route_waits[before:]) < 5  # the refresh is blocked for 30s
    assert not release.is_set()
    assert slow["ollama_running"] is True
    assert [m["name"] for m in slow["installed_models"]] == ["model-a"]  # what it last knew
    # A third poll while the refresh is still out does not start another.
    client.get("/models/status")
    assert len(calls) == 2
    release.set()
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        body = client.get("/models/status").json()
        if [m["name"] for m in body["installed_models"]] == ["model-b"]:
            break
        time.sleep(0.05)
    else:
        raise AssertionError("the refresh never landed")


def test_status_reports_a_runner_that_goes_away_when_it_answers(client, monkeypatch):
    """The budget only ever hides lateness: a runner that refuses the
    connection is reported as down on that same poll."""
    from tessellate.ai.ollama_client import OllamaClient, OllamaError
    from tessellate.core import deps

    ollama = OllamaClient("http://127.0.0.1:9")
    monkeypatch.setattr(deps, "get_ollama", lambda: ollama)
    state = {"up": True}

    def list_models():
        if not state["up"]:
            raise OllamaError("refused")
        return [{"name": "model-a", "size": 1}]

    monkeypatch.setattr(ollama, "list_models", list_models)
    assert client.get("/models/status").json()["ollama_running"] is True
    state["up"] = False
    body = client.get("/models/status").json()
    assert body["ollama_running"] is False and body["installed_models"] == []


def test_a_start_up_choice_is_said_with_its_reason_until_one_is_picked(client, monkeypatch):
    """The owner, 2026-10-07: a fresh install with models present said Atlas
    "was running llama3.2, which is not installed any more". Never chosen
    reads as never chosen; a start-up choice carries its why until a model
    is picked by hand."""
    from tessellate.api import app as app_module
    from tessellate.core import deps

    ollama = deps.get_ollama()
    monkeypatch.setattr(ollama, "is_running", lambda: True)
    monkeypatch.setattr(ollama, "list_models", lambda: [{"name": "granite4.1:3b", "size": 2 * 1024**3}])
    #: A fresh install: nothing stored, so the default name stands in.
    deps.get_config()._preferences.pop("chat_model", None)
    body = client.get("/models/status").json()
    assert body["chat_model_chosen"] is False and body["chat_model_chosen_why"] == ""
    app_module._choose_chat_model_if_missing()
    body = client.get("/models/status").json()
    assert body["chat_model"] == "granite4.1:3b" and body["chat_model_chosen"] is True
    assert "llama3.2 is not installed" in body["chat_model_chosen_why"]
    response = client.post("/models/chat-model", json={"name": "granite4.1:3b"})
    assert response.status_code == 200
    assert client.get("/models/status").json()["chat_model_chosen_why"] == ""
    js = frontend_text("status.js")
    assert "sayChatModelChosen(modelStatus);" in js and 'ensureModule("modelChosen")' in js
    #: L671: the one line names the background and picture models too, from
    #: fields the status already carries, and is shown once per browser. It
    #: lives in a lazy file so the boot scripts stay under the gzip ratchet.
    lazy = (Path(__file__).resolve().parents[1] / "frontend" / "js" / "model-chosen.js").read_text(encoding="utf-8")
    assert '"Change"' in lazy and "utility_model_resolved" in lazy and "vision_model_resolved" in lazy
    assert "prefs.get(key)" in lazy and "!" not in lazy.split("toastAction(")[1].split("`")[1].replace("${", "")
    assert "utility_model_resolved" in client.get("/models/status").json()


def test_suggested_shares_the_status_polls_model_list(client, monkeypatch, route_waits):
    """INBOX 1415: `/models/suggested` took 4.1s in the owner's lag log. It
    asked the runner for its model list inline, unbudgeted, while the status
    poll already keeps that answer: with one known, the shortlist serves it
    and leaves the refresh to finish on its own thread."""
    import threading

    from tessellate.ai.ollama_client import OllamaClient
    from tessellate.api import routes_models
    from tessellate.core import deps

    ollama = OllamaClient("http://127.0.0.1:9")
    monkeypatch.setattr(deps, "get_ollama", lambda: ollama)
    monkeypatch.setattr(routes_models, "INSTALLED_REFRESH_BUDGET", 0.3)
    monkeypatch.setattr(routes_models, "_loaded_names", set)
    release = threading.Event()
    calls: list[int] = []
    name = next(iter(routes_models.SUGGESTED_MODELS.values()))[0]["name"]

    def list_models():
        calls.append(1)
        if len(calls) > 1:
            release.wait(30)
        return [{"name": name, "size": 3 * 1024**3}]

    monkeypatch.setattr(ollama, "list_models", list_models)
    client.get("/models/suggested")  # nothing known yet: it waits, as the poll does
    before = len(route_waits)
    body = client.get("/models/suggested").json()
    assert sum(route_waits[before:]) < 5 and not release.is_set()  # the refresh is blocked for 30s
    release.set()
    entry = next(m for models in body.values() for m in models if m["name"] == name)
    assert entry["size_source"] == "measured"


def test_suggested_does_not_wait_for_a_busy_runner_even_on_the_first_call(client, monkeypatch, route_waits):
    """INBOX 1419: /models/suggested took 4.1s on a runner busy loading. With
    no answer known yet it used to wait for the whole list call; the shortlist
    now answers from the shipped sizes within the budget, and the launch
    warm-up has usually filled the list before anyone opens Settings."""
    import threading

    from tessellate.ai.ollama_client import OllamaClient
    from tessellate.api import routes_models
    from tessellate.core import deps

    ollama = OllamaClient("http://127.0.0.1:9")
    monkeypatch.setattr(deps, "get_ollama", lambda: ollama)
    monkeypatch.setattr(routes_models, "INSTALLED_REFRESH_BUDGET", 0.3)
    release = threading.Event()
    monkeypatch.setattr(ollama, "list_models", lambda: release.wait(30) or [])
    monkeypatch.setattr(ollama, "loaded_models", lambda: release.wait(30) or [])
    body = client.get("/models/suggested")
    allowed = sum(route_waits)
    release.set()
    assert body.status_code == 200
    assert allowed < 5


def test_the_launch_warm_up_fills_the_list_the_first_poll_reads(client, monkeypatch):
    import time

    from tessellate.ai.ollama_client import OllamaClient
    from tessellate.api import routes_models
    from tessellate.core import deps

    ollama = OllamaClient("http://127.0.0.1:9")
    monkeypatch.setattr(deps, "get_ollama", lambda: ollama)
    monkeypatch.setattr(ollama, "list_models", lambda: [{"name": "model-a", "size": 1}])
    key = routes_models._flight_key(ollama)
    routes_models._installed_known.pop(key, None)
    routes_models.prewarm_installed()
    deadline = time.monotonic() + 5
    while key not in routes_models._installed_known and time.monotonic() < deadline:
        time.sleep(0.01)
    assert routes_models._installed_known[key][0]["name"] == "model-a"
    # the status poll's capability wrapper shares that flight and its answer
    assert routes_models._flight_key(routes_models._CachedCapabilities(ollama)) == key


def test_a_slow_runner_costs_each_poll_the_short_budget_not_two_and_a_half_seconds(client, monkeypatch, route_waits):
    """INBOX 1426 L1: `/models/status` took 2.5s on every poll against a runner
    that answers in 5s, because each poll found no refresh in flight, started
    one and waited the old budget for it. The hot budget is a fraction of a
    second, so three polls against a stuck runner cost about a second."""
    import threading

    from tessellate.ai.ollama_client import OllamaClient
    from tessellate.api import routes_models
    from tessellate.core import deps

    ollama = OllamaClient("http://127.0.0.1:9")
    monkeypatch.setattr(deps, "get_ollama", lambda: ollama)
    assert routes_models.INSTALLED_REFRESH_BUDGET <= 0.5
    release = threading.Event()
    calls: list[int] = []

    def list_models():
        calls.append(1)
        if len(calls) > 1:
            release.wait(30)
        return [{"name": "model-a", "size": 1}]

    monkeypatch.setattr(ollama, "list_models", list_models)
    client.get("/models/status")  # the first answer
    before = len(route_waits)
    for _ in range(3):
        body = client.get("/models/status").json()
        assert [m["name"] for m in body["installed_models"]] == ["model-a"]
    allowed = sum(route_waits[before:])
    release.set()
    assert allowed < 2.0


def test_the_first_poll_against_a_busy_runner_says_checking_instead_of_waiting(client, monkeypatch, route_waits):
    """INBOX 1426 L1: four polls in the first six seconds took 3.2 to 5.0s
    each while the runner loaded the filing model. With nothing known the poll
    waits the cold budget, then says `ollama_checking` (not "down"), and the
    answer that lands is served by the next one."""
    import threading
    import time

    from tessellate.ai.ollama_client import OllamaClient
    from tessellate.api import routes_models
    from tessellate.core import deps

    ollama = OllamaClient("http://127.0.0.1:9")
    monkeypatch.setattr(deps, "get_ollama", lambda: ollama)
    monkeypatch.setattr(routes_models, "INSTALLED_COLD_BUDGET", 0.2)
    client.get("/health")  # the app's first request pays its own warm-up (3.8 s on CI); time the poll alone
    monkeypatch.setattr(ollama, "list_models", lambda: [])
    client.get("/models/status")  # and the status route's own first-call costs (3.1 s under a loaded CI leg)
    key = routes_models._flight_key(ollama)
    for _ in range(200):  # that warm-up's own flight must land before the timed poll starts a fresh one
        if key not in routes_models._installed_flights:
            break
        time.sleep(0.05)
    routes_models._installed_known.pop(key, None)
    release = threading.Event()
    monkeypatch.setattr(ollama, "list_models", lambda: (release.wait(30), [{"name": "model-a", "size": 1}])[1])
    before = len(route_waits)
    first = client.get("/models/status").json()
    assert sum(route_waits[before:]) < 3 and not release.is_set()
    assert first["ollama_checking"] is True and first["ollama_running"] is False
    release.set()
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        body = client.get("/models/status").json()
        if body["ollama_running"]:
            break
        time.sleep(0.05)
    else:
        raise AssertionError("the answer never landed")
    assert body["ollama_checking"] is False
    assert [m["name"] for m in body["installed_models"]] == ["model-a"]


def test_the_loaded_models_question_is_asked_once_while_it_is_out(client, monkeypatch):
    """INBOX 1426 L1: `/models/suggested` asked the runner what it holds in
    memory on every call, a worker held for the runner's whole timeout each
    time. One question at a time; the last answer is served meanwhile."""
    import threading

    from tessellate.ai.ollama_client import OllamaClient
    from tessellate.api import routes_models
    from tessellate.core import deps

    ollama = OllamaClient("http://127.0.0.1:9")
    monkeypatch.setattr(deps, "get_ollama", lambda: ollama)
    monkeypatch.setattr(routes_models, "INSTALLED_REFRESH_BUDGET", 0.1)
    monkeypatch.setitem(routes_models._loaded_state, "busy", False)
    monkeypatch.setitem(routes_models._loaded_state, "answered", False)
    release = threading.Event()
    asked: list[int] = []
    monkeypatch.setattr(ollama, "loaded_models", lambda: (asked.append(1), release.wait(30), ["m:latest"])[2])
    routes_models._loaded_names()
    routes_models._loaded_names()
    routes_models._loaded_names()
    assert len(asked) == 1
    release.set()


def test_status_does_not_probe_the_runner_a_second_time_for_embedding_ready(client, monkeypatch):
    """INBOX 1516: `/models/status` 3198 ms. On the Ollama embedding backend
    `EmbeddingService.is_ready` made its own GET of the runner on every poll,
    which waits out the probe timeout when the runner is busy loading a model.
    The poll already asked (the model-list flight), so it reads that answer."""
    from tessellate.ai import ollama_client
    from tessellate.ai.ollama_client import OllamaClient
    from tessellate.core import deps

    ollama = OllamaClient("http://127.0.0.1:9")
    monkeypatch.setattr(deps, "get_ollama", lambda: ollama)
    monkeypatch.setattr(ollama, "list_models", lambda: [{"name": "model-a", "size": 1}])
    manager = deps.get_model_manager()
    monkeypatch.setattr(manager, "embedding_backend", lambda: "ollama")
    probes: list[str] = []
    monkeypatch.setattr(ollama_client.requests, "get", lambda url, **kw: probes.append(url) or (_ for _ in ()).throw(AssertionError(url)))
    monkeypatch.setattr(deps.get_embeddings(), "_ollama", ollama)
    client.get("/models/status")  # starts the list flight
    for _ in range(200):  # the flight lands on its own thread; a loaded CI leg can poll before it does
        body = client.get("/models/status").json()
        if body["ollama_running"]:
            break
        time.sleep(0.05)
    assert body["ollama_running"] is True
    assert body["embedding_ready"] is True
    assert probes == []


def test_an_answered_probe_is_believed_for_a_moment_and_a_failure_clears_it(monkeypatch):
    """INBOX 1516: every liveness check made a real GET, free against a runner
    that answers and the whole probe timeout against one that is busy."""
    from tessellate.ai import ollama_client
    from tessellate.ai.ollama_client import OllamaClient

    now = [100.0]
    monkeypatch.setattr(ollama_client, "_clock", lambda: now[0])
    ollama_client._down_until.clear()
    gets: list[str] = []

    class Ok:
        def raise_for_status(self):
            return None

    monkeypatch.setattr(ollama_client.requests, "get", lambda url, **kw: gets.append(url) or Ok())
    runner = OllamaClient("http://127.0.0.1:9")
    assert runner.is_running() and runner.is_running() and runner.is_running()
    assert len(gets) == 1
    now[0] += ollama_client.UP_TTL_SECONDS + 0.1
    assert runner.is_running()
    assert len(gets) == 2
    ollama_client.mark_quiet(runner.base_url)
    assert not ollama_client.recently_up(runner.base_url)
    assert runner.is_running() is False
    assert len(gets) == 2
    ollama_client._down_until.clear()


def test_polls_behind_a_silent_runner_do_not_each_wait_the_budget_again(client, monkeypatch, route_waits):
    """INBOX 1516: the refresh wait is counted from the request's start, so a
    runner silent for a while costs the polls behind it nothing (53 to 62 ms
    a poll measured against a runner that takes 5 s)."""
    import threading

    from tessellate.ai.ollama_client import OllamaClient
    from tessellate.api import routes_models
    from tessellate.core import deps

    ollama = OllamaClient("http://127.0.0.1:9")
    monkeypatch.setattr(deps, "get_ollama", lambda: ollama)
    monkeypatch.setattr(routes_models, "INSTALLED_REFRESH_BUDGET", 0.4)
    release = threading.Event()
    calls: list[int] = []

    def list_models():
        calls.append(1)
        if len(calls) > 1:
            release.wait(30)
        return [{"name": "model-a", "size": 1}]

    monkeypatch.setattr(ollama, "list_models", list_models)
    client.get("/models/status")
    client.get("/models/status")  # starts the stuck flight, pays the budget once
    #: Intent, not a wall clock: every poll behind it is offered no wait at all.
    (flight,) = [f for f in routes_models._installed_flights.values() if not f.done.is_set()]
    offered: list[float] = []
    stuck = flight.done

    class Spy:
        def __getattr__(self, name):  # noqa: ANN204
            return getattr(stuck, name)

        def wait(self, timeout=None):  # noqa: ANN001, ANN202
            offered.append(timeout)
            return stuck.wait(timeout)

    flight.done = Spy()
    try:
        for _ in range(5):
            client.get("/models/status")
    finally:
        flight.done = stuck
        release.set()
    assert offered and offered == [0.0] * len(offered), offered


def test_a_finished_download_is_in_the_installed_list_of_the_poll_that_reports_it(ai_client, fake_ollama, monkeypatch):
    """CI on PR 212 (3.12): the poll that said a pull succeeded still listed the models from before it. A poll
    waits `INSTALLED_REFRESH_BUDGET` for the runner's list and otherwise serves the last one, so on a loaded
    machine "Downloaded" arrived beside a list without the model. A runner that answers its list in 0.12 s
    (over the 0.05 s budget, under the cold 0.2 s) made that certain, but against a wall clock: a stalled
    worker could fall either side of those budgets. Budgets of zero make it certain without one: no poll
    waits for any list, so every poll is offered the one it knew before."""
    from tessellate.api import routes_models

    monkeypatch.setattr(routes_models, "INSTALLED_REFRESH_BUDGET", 0.0)
    monkeypatch.setattr(routes_models, "INSTALLED_COLD_BUDGET", 0.0)
    _wait_for(ai_client, lambda b: any(m["name"] == "llama3.2:latest" for m in b["installed_models"]))
    started = ai_client.post("/models/pull", json={"name": "nomic-embed-text"})
    assert started.status_code == 200
    body = _wait_for(ai_client, lambda b: b["pulls"].get("nomic-embed-text", {}).get("status") == "success")
    assert any(m["name"] == "nomic-embed-text" for m in body["installed_models"]), body["installed_models"]


def test_a_finished_download_reads_as_running_until_the_runner_lists_it(ai_client, fake_ollama, monkeypatch):
    """The flake above, made certain: a runner whose list lags the pull. "Done" must mean "listed" in the
    same poll, so until the list has the model the poll still reports the download running, all of it done."""
    real = fake_ollama.list_models
    hide = {"on": True}
    monkeypatch.setattr(
        fake_ollama, "list_models", lambda: [m for m in real() if not (hide["on"] and m["name"].startswith("nomic-embed-text"))]
    )
    _wait_for(ai_client, lambda b: any(m["name"] == "llama3.2:latest" for m in b["installed_models"]))
    started = ai_client.post("/models/pull", json={"name": "nomic-embed-text"})
    assert started.status_code == 200
    body = _wait_for(ai_client, lambda b: b["pulls"].get("nomic-embed-text", {}).get("done", 0) > 0 and b["pulls"]["nomic-embed-text"]["done"] == b["pulls"]["nomic-embed-text"]["total"])
    assert body["pulls"]["nomic-embed-text"]["status"] == "running"
    hide["on"] = False
    body = _wait_for(ai_client, lambda b: b["pulls"].get("nomic-embed-text", {}).get("status") == "success")
    assert any(m["name"] == "nomic-embed-text" for m in body["installed_models"])


def test_a_list_slower_than_every_budget_never_shows_downloaded_beside_the_old_list(ai_client, fake_ollama, monkeypatch):
    """CI on #230 (3.13, loaded): the runner's list outlasted even the cold budget, so the poll said "success"
    beside the list from before the download. Until the list shows the model, the poll reports it still
    running. A list that takes 0.4 s (twice `INSTALLED_COLD_BUDGET`) failed this every time before."""
    real = fake_ollama.list_models

    def slow_list():
        answer = real()
        time.sleep(0.4)
        return answer

    _wait_for(ai_client, lambda b: any(m["name"] == "llama3.2:latest" for m in b["installed_models"]))
    monkeypatch.setattr(fake_ollama, "list_models", slow_list)
    pulled = ai_client.post("/models/pull", json={"name": "nomic-embed-text"})
    assert pulled.status_code == 200
    seen = []

    def done(body):
        seen.append(body)
        return body["pulls"].get("nomic-embed-text", {}).get("status") == "success"

    body = _wait_for(ai_client, done)
    assert any(m["name"] == "nomic-embed-text" for m in body["installed_models"]), body["installed_models"]
    for earlier in seen:
        if earlier["pulls"].get("nomic-embed-text", {}).get("status") == "success":
            assert any(m["name"] == "nomic-embed-text" for m in earlier["installed_models"])


def test_a_failing_model_list_does_not_hold_a_finished_download(ai_client, fake_ollama, monkeypatch):
    """Review of PR 253: a list that errors after the download finished is its answer, so the download is
    reported as it is, not held at "running" for PULL_LIST_RETRY_SECONDS (10 s, past this wait)."""
    from tessellate.ai.ollama_client import OllamaError

    def refused():
        raise OllamaError("refused")

    _wait_for(ai_client, lambda b: any(m["name"] == "llama3.2:latest" for m in b["installed_models"]))
    monkeypatch.setattr(fake_ollama, "list_models", refused)
    started = ai_client.post("/models/pull", json={"name": "nomic-embed-text"})
    assert started.status_code == 200
    _wait_for(ai_client, lambda b: b["pulls"].get("nomic-embed-text", {}).get("status") == "success", timeout=4.0)

