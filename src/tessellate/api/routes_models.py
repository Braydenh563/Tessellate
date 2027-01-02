"""Model Manager endpoints (plan §6.5).

Everything is written so the app degrades gracefully: Ollama being
absent turns into flags in /models/status, never an error.
"""

from __future__ import annotations

import functools
import logging
import threading
import time
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from tessellate.ai import cloud_models, model_cards, model_digests, ollama_client, sampling
from tessellate.ai import embeddings as embeddings_module
from tessellate.ai import model_manager as jobs
from tessellate.ai.model_manager import (
    COMPOSER_ONLY,
    FOLLOW_CHAT_MODEL,
    FOLLOW_SENTINELS,
    FOLLOW_UTILITY_MODEL,
    SUGGESTED_MODELS,
)
from tessellate.ai.ollama_client import OllamaError
from tessellate.api.this_computer import this_computer_only
from tessellate.core import bundled, deadline, deps, hardware, model_gate, names, ocr, security
from tessellate.core import jobs as bgpool
from tessellate.core.deps import get_session
from tessellate.core.logbuffer import safe_value
from tessellate.entry.manager import log_action
from tessellate.search import search_manager

router = APIRouter(prefix="/models", tags=["models"])


#: A model name is a short tag ("qwen2.5:1.5b-instruct-q4_K_M"); unbounded, a
#: 300k-character name was echoed whole in the 400 (deep audit 1212 harness row 15).
MODEL_NAME_MAX = 200


class ChatModelBody(BaseModel):
    name: str = Field(max_length=MODEL_NAME_MAX)


class EmbeddingBackendBody(BaseModel):
    #: "sentence-transformers" is the engine's name before fastembed, still
    #: taken from a page or script that has not reloaded, and read as fastembed.
    backend: Literal["fastembed", "sentence-transformers", "ollama"]
    model: str | None = None  # required when backend == "ollama"


class PullBody(BaseModel):
    name: str = Field(max_length=MODEL_NAME_MAX)


class UtilityModelBody(BaseModel):
    # "" means "use the chat model".
    name: str = Field(default="", max_length=MODEL_NAME_MAX)


class FeatureModelBody(BaseModel):
    """One surface, and the model it should run on.

    `feature` is a key from `model_manager.FEATURES`; anything else is a 400
    rather than a saved preference nothing reads. `name` empty means
    "inherited": the feature goes back to the role it falls back to.
    """

    feature: str = Field(min_length=1, max_length=40)
    name: str = Field(default="", max_length=MODEL_NAME_MAX)


class VisionModelBody(BaseModel):
    # "" means "auto-detect", the first installed model that declares the
    # "vision" capability. See ModelManager.resolve_vision_model.
    name: str = Field(default="", max_length=MODEL_NAME_MAX)


class ProviderBody(BaseModel):
    """Which backend serves the chat model, and where it lives (§6).

    `base_url` empty means "the default for that provider", which is the
    common case: Ollama on 11434, LM Studio on 1234. Anyone running llama.cpp
    or vLLM has chosen their own port and fills it in.
    """

    provider: Literal["ollama", "openai", "builtin"]
    base_url: str = ""
    api_key: str | None = None  # None = leave whatever is stored alone


#: What to call the backend in a message the user reads. "Ollama isn't
#: running" is confusing advice when the app was pointed at LM Studio.
_BACKEND_LABELS = {"ollama": "Ollama", "openai": "the model server", "builtin": "the built-in model"}


def _backend_label() -> str:
    provider = str(
        deps.get_config().get_preference("llm_provider", "ollama") or "ollama"
    )
    return _BACKEND_LABELS.get(provider, "the model server")


def _installed_models(running: bool) -> list[dict]:
    if not running:
        return []
    try:
        return [
            {"name": m.get("name", ""), "size": m.get("size", 0), "uses": model_cards.installed_uses(m)}
            for m in deps.get_ollama().list_models()
        ]
    except OllamaError:
        return []


#: How long a poll waits on the runner's model list when it already has an
#: answer to fall back on. Short on purpose: the list is one call on Ollama
#: (5s timeout) and up to two on an OpenAI-dialect server (5s each), made while
#: that same runner may be busy loading a model (the filing model warms at
#: every launch). It was 2.5s, and a runner that stays slow cost every poll the
#: whole of it (INBOX 1426 L1: `/models/status` 2.5s in a row, measured
#: against a runner that answers in 5s); a runner that answers is heard within
#: this, one that does not is served from the last answer. 0.05, not 0.25
#: (INBOX 1492, the owner's lag log: `/models/status` 3743 ms): a local runner
#: answers its list in a few milliseconds, so the wait buys nothing it needs,
#: and the 0.25 was paid by every one of the boot's polls, in a thread pool the
#: unlock burst already fills.
INSTALLED_REFRESH_BUDGET = 0.05
#: The first poll after a start has no answer to fall back on. It waits this
#: long for the launch warm-up, then says `ollama_checking` and lets the page
#: ask again in a moment, rather than holding the page for the runner's own
#: timeout (INBOX 1426 L1: 3.2 to 5.0s at boot, four polls in six seconds).
#: 0.2, not 1.0 (INBOX 1492): against a runner that takes 5s the first poll
#: held a pool thread for the whole of the second, measured 1,012 ms on every
#: one of four polls, 0.2 now; the list is asked for at launch (`prewarm_installed`),
#: so by the time anyone has unlocked it is almost always known.
INSTALLED_COLD_BUDGET = 0.2


class _ListFlight:
    """One model-list request to the runner, in flight on its own thread."""

    def __init__(self) -> None:
        self.done = threading.Event()
        self.started = time.monotonic()
        self.result: list[dict] | None = None  # None: the runner did not answer
        self.error: BaseException | None = None


_installed_lock = threading.Lock()
_installed_known: dict[tuple[str, str], list[dict] | None] = {}
#: When the request behind each `_installed_known` list was sent (monotonic): a download is only reported
#: finished alongside a list asked after it finished (`_installed_after_pulls`).
_installed_known_asked: dict[tuple[str, str], float] = {}
_installed_flights: dict[tuple[str, str], _ListFlight] = {}
#: Runners whose first, cold poll already waited `INSTALLED_COLD_BUDGET` and
#: heard nothing: the polls after it do not wait again (INBOX 1492: a runner
#: that takes 5s cost four polls 0.2s each, measured 212 and 226 ms where a
#: poll that waits for nothing is 10 ms). Cleared when the list arrives.
_installed_cold_paid: set[tuple[str, str]] = set()


def prewarm_installed() -> None:
    """Ask the runner for its model list at launch, on a thread of its own, so
    the first /models/status and /models/suggested find an answer known
    (INBOX 1419: both waited 4s for a runner busy loading). Never raises."""
    try:
        client = deps.get_ollama()
        key = _flight_key(client)
        with _installed_lock:
            if key in _installed_flights or key in _installed_known:
                return
            _start_flight(client, key)
        if _ocr_probe_state["value"] is None:
            bgpool.thread("ocr-probe", _ocr_probe_refresh)  # the first poll then finds the reader known
    except Exception:  # noqa: BLE001  # a warm-up must never stop the launch
        logging.getLogger(__name__).info("model list warm-up skipped; Settings asks again when opened", exc_info=True)


def _start_flight(client, key: tuple[str, str]) -> "_ListFlight":  # noqa: ANN001
    """Begin the one list request for `key`; the caller holds `_installed_lock`."""
    flight = _installed_flights[key] = _ListFlight()
    bgpool.thread("models-list", functools.partial(_run_list_flight, client, key, flight))
    return flight


def _flight_key(client) -> tuple[str, str]:  # noqa: ANN001
    inner = getattr(client, "_client", client)  # the capability wrapper shares its runner's flight
    return (type(inner).__name__, str(getattr(inner, "base_url", "")))


def _installed_or_last_known(client, *, patient: bool = True) -> list[dict] | None:  # noqa: ANN001
    """The runner's installed models: None when it is not answering."""
    return _installed_state(client, patient=patient)[0]


def _installed_state(client, *, patient: bool = True) -> tuple[list[dict] | None, bool]:  # noqa: ANN001
    """`(models, checking)`: the list is None when the runner is not answering,
    and `checking` says the None is "no answer yet", not "down".

    The poll used to make this call itself, so a runner that was merely busy
    (loading the filing model at launch, generating) held the poll for its
    own timeout, 5s or 10s, against the browser's 8s: `GET /models/status:
    signal timed out`, twice in the owner's first minute. The call now runs on
    its own thread, one at a time per runner. A poll waits for it only as long
    as `INSTALLED_REFRESH_BUDGET` when it already knows an answer, and serves
    that answer otherwise; the refresh still lands for the next poll. With no
    answer known yet (the first poll after a start, or a changed address) it
    waits `INSTALLED_COLD_BUDGET` and then reports `checking`. The budget only
    hides lateness: a runner that refuses the connection answers at once, and
    is reported down on that poll.
    """
    key = _flight_key(client)
    with _installed_lock:
        flight = _installed_flights.get(key)
        if flight is None:
            flight = _start_flight(client, key)
        has_known = key in _installed_known
        last_known = _installed_known.get(key)
    #: `patient=False` (the shortlist) never waits past the short budget: sizes
    #: fall back to the shipped figures, which is better than a blank card list.
    cold = bool(patient and not has_known)
    wait = (0 if key in _installed_cold_paid else INSTALLED_COLD_BUDGET) if cold else INSTALLED_REFRESH_BUDGET
    #: Counted from when the request was sent, not from this poll: a runner that
    #: has been silent for a second is not given another 50 ms by every poll
    #: that arrives behind it (INBOX 1516: measured 53 to 62 ms a poll against a
    #: runner that takes 5 s, 3 ms with the wait spent once).
    flight.done.wait(max(0.0, wait - (time.monotonic() - flight.started)))
    if not flight.done.is_set():
        if cold:
            _installed_cold_paid.add(key)
        return last_known, not has_known
    if flight.error is not None:
        raise flight.error
    return flight.result, False


def _run_list_flight(client, key: tuple[str, str], flight: _ListFlight) -> None:  # noqa: ANN001
    try:
        flight.result = [
            {"name": m.get("name", ""), "size": m.get("size", 0), "uses": model_cards.installed_uses(m), "details": m.get("details") or {}}
            for m in client.list_models()
        ]
    except OllamaError:
        flight.result = None
    except Exception as exc:  # noqa: BLE001 - handed to the poll that waits, as a direct call would
        flight.error = exc
    finally:
        with _installed_lock:
            if flight.error is None:
                _installed_known[key] = flight.result
                _installed_known_asked[key] = flight.started
                _installed_cold_paid.discard(key)
            _installed_flights.pop(key, None)
        flight.done.set()


#: A finished download, by name, and when a poll first saw it finish (monotonic). That poll waits, once, up to
#: `INSTALLED_COLD_BUDGET` for a model list asked after that moment: a poll otherwise serves the list it knows
#: after `INSTALLED_REFRESH_BUDGET`, and on a busy machine the poll that said "success" listed the models from
#: before the download (CI on PR 212). A name no longer among the pulls is forgotten, so a second download of it
#: waits again.
_pull_done_seen: dict[str, float] = {}
#: How long after a download finishes a poll that still does not list it asks the runner again.
PULL_LIST_RETRY_SECONDS = 10.0


def _recent_pulls(pulls: dict[str, dict], now: float) -> tuple[list[str], list[str], float]:
    """`(new, recent, since)`: downloads first seen finishing on this poll, all those seen in the last
    `PULL_LIST_RETRY_SECONDS`, and when the earliest of those finished."""
    with _installed_lock:
        for name in [n for n in _pull_done_seen if pulls.get(n, {}).get("status") != "success"]:
            del _pull_done_seen[name]
        new = [n for n, job in pulls.items() if job.get("status") == "success" and n not in _pull_done_seen]
        _pull_done_seen.update(dict.fromkeys(new, now))
        #: A download seen finishing in the last few seconds and still not listed is asked about again by the
        #: next poll too: on a busy machine the first poll's wait ran out before the list came back, and every
        #: poll after it served the list from before the download (CI on PR 216, 3.11).
        recent = [n for n in pulls if n in _pull_done_seen and now - _pull_done_seen[n] < PULL_LIST_RETRY_SECONDS]
        return new, recent, min((_pull_done_seen[n] for n in recent), default=now)


def _installed_after_pulls(client, installed: list[dict], pulls: dict[str, dict]) -> tuple[list[dict], dict[str, dict]]:  # noqa: ANN001
    """`(installed, pulls)`. A download whose model the list does not show yet is reported still running, for
    up to `PULL_LIST_RETRY_SECONDS`: "Downloaded" then never arrives beside the list from before it, however
    long the runner's list takes on a loaded machine (CI on #230, 3.13), and no poll waits longer for it."""
    listed = _installed_listing_pulls(client, installed, pulls)
    return listed, _pulls_as_listed(pulls, listed)


def _installed_listing_pulls(client, installed: list[dict], pulls: dict[str, dict]) -> list[dict]:  # noqa: ANN001
    now = time.monotonic()
    new, recent, since = _recent_pulls(pulls, now)
    fresh = [n for n in recent if not _name_matches(n, installed)]
    if not fresh:
        return installed
    key = _flight_key(client)
    #: The poll that first sees the download finish waits the cold budget; the retries after it only the short
    #: one, so a model the runner never lists (a renamed tag) cannot slow every poll for the whole window.
    deadline = now + (INSTALLED_COLD_BUDGET if any(n in new for n in fresh) else INSTALLED_REFRESH_BUDGET)
    while time.monotonic() < deadline:
        with _installed_lock:
            flight = _installed_flights.get(key) or _start_flight(client, key)
        flight.done.wait(max(0.0, deadline - time.monotonic()))
        if not flight.done.is_set():
            break
        if flight.started >= since:  # asked after the download finished: its answer, or what was known
            return flight.result if flight.error is None and flight.result is not None else installed
    # A runner that refuses the list (OllamaError) has answered too; only an
    # unexpected error leaves it unanswered, and then a finished pull reads
    # "running" (bar full, its counts kept) for at most PULL_LIST_RETRY_SECONDS.
    with _installed_lock:
        answered = _installed_known_asked.get(key, float("-inf")) >= since
    if not answered:
        for name in fresh:
            pulls[name] = {**pulls[name], "status": "running"}
    return installed


def _pulls_as_listed(pulls: dict[str, dict], installed: list[dict]) -> dict[str, dict]:
    """A download the runner has finished but does not list yet still reads as running, all of it done:
    "Downloaded" beside a list without the model was the flake on PR 212, 216 and 222. Only for
    `PULL_LIST_RETRY_SECONDS`, so a model the runner never lists (a renamed tag) does not spin for ever."""
    now = time.monotonic()
    with _installed_lock:
        waiting = {
            n for n, job in pulls.items()
            if job.get("status") == "success" and now - _pull_done_seen.get(n, now) < PULL_LIST_RETRY_SECONDS
        }
    waiting = {n for n in waiting if not _name_matches(n, installed)}
    return {n: ({**job, "status": "running"} if n in waiting else job) for n, job in pulls.items()}


def _name_matches(wanted: str, installed: list[dict]) -> bool:
    """'llama3.2' should match an installed 'llama3.2:latest'."""
    names = {m["name"] for m in installed}
    names |= {name.split(":")[0] for name in names}
    return wanted in names


class _CachedCapabilities:
    """`ollama`, answering `supports()` from what it already knows.

    /models/status is polled (every second while a job runs, every thirty
    idle) with an 8s budget in the browser, and it resolved the vision and
    OCR models by asking each installed model its capabilities, one
    `/api/show` round trip each at up to 5s apiece, in turn. The answers are
    cached per process, so this only bit on the first polls after a start,
    and it bit reliably: reported as `GET /models/status: signal timed out`
    twice in the first minute, while the embedding model was loading.

    So the poll never asks: an unknown model reads as "unknown" (None, which
    every caller already treats as "not this one" for auto-detection), and a
    background thread asks for the rest, so the next poll has the answer.
    """

    def __init__(self, client) -> None:
        self._client = client
        self._shown = getattr(client, "_shown", None)

    def __getattr__(self, name):
        return getattr(self._client, name)

    def supports(self, model: str, capability: str):
        if self._shown is None:
            return self._client.supports(model, capability)
        if model not in self._shown:
            _warm_capabilities(self._client, model)
            return None
        return self._client.supports(model, capability)


_warming: set[str] = set()
_warming_lock = threading.Lock()


def _warm_capabilities(client, model: str) -> None:
    """Ask `client` about `model` once, off the request thread."""
    with _warming_lock:
        if model in _warming:
            return
        _warming.add(model)

    def run() -> None:
        try:
            client.show(model)
        finally:
            with _warming_lock:
                _warming.discard(model)

    # On the pool (F7): a short call to the model server, no session, no
    # result to wait for; the next status poll reads what it learned.
    from tessellate.core import jobs

    jobs.enqueue("model-info", run, name=model)



def _builtin_embedding_install_state() -> dict:
    from tessellate.core import extras

    try:
        extra = extras.EXTRAS_BY_ID["semantic"]
        state = extras.current()
        return {
            "builtin_embedding_installed": bool(extras.is_installed(extra)),
            "builtin_embedding_download_mb": extras.download_mb(extra),
            "builtin_embedding_installing": bool(state.running and state.extra_id == "semantic"),
        }
    except Exception:  # noqa: BLE001 - a status field must never fail the status
        logging.getLogger(__name__).warning(
            "couldn't read the built-in search model's install state", exc_info=True
        )
        return {"builtin_embedding_installed": True, "builtin_embedding_installing": False}


def _warm_after_pull(name: str) -> None:
    """A finished download of the model filing will use is loaded at once, so
    the first note after a fresh install's pull is not the one that waits for
    the cold load (the launch warm-up ran before the model existed)."""
    from tessellate.ai import janitor

    manager = deps.get_model_manager()
    if jobs.same_model_name(name, manager.utility_model()):
        bgpool.enqueue("warm-filing", janitor.warm_filing_model, manager, deps.get_ollama(), dedupe_key="warm-filing")


jobs.AFTER_PULL.append(_warm_after_pull)


def _warm_quietly(model_manager, ollama) -> None:  # noqa: ANN001
    from tessellate.ai import janitor

    with deadline.background() as stop:
        janitor.warm_filing_model(model_manager, ollama)
    if model_gate.gave_way(stop):
        _start_work.timer = bgpool.timer(model_gate.RETRY_SECONDS, _start_work, True)


def _start_work(reachable: bool) -> None:
    """The page start's model work, run once the quiet window is over."""
    from tessellate.entry import filing_retry

    _start_work.timer = None
    if reachable:
        bgpool.enqueue("warm-filing", _warm_quietly, deps.get_model_manager(), deps.get_ollama(), dedupe_key="warm-filing")
    #: Only when a note is waiting: queued unconditionally, a launch with no
    #: notes still showed "Filing a note" in Activity and in the bell (scan
    #: 2026-10-11, one more row per page load).
    if filing_retry.stand_ins_waiting():
        bgpool.enqueue("file-entry", filing_retry.retry_stand_ins, dedupe_key="retry-stand-ins")


_start_work.timer = None


@router.post("/warm-filing")
def warm_filing() -> dict:
    """Load the filing model and re-ask for notes left as stand-ins when the
    app last closed. Asked for by the page once it is unlocked, not at app
    construction, where it ran for every test app. Both are pool jobs: the
    warm-up on the cpu lane so a note saved meanwhile is not queued behind
    it, the retry on the model lane with the filing it belongs to."""
    #: The graphics card is read by starting a program (up to 3s, cached five
    #: minutes): read it now, so Settings' first model list does not wait on it
    #: (INBOX 1415).
    bgpool.thread("gpu-probe", hardware.detect_gpus)
    ollama = deps.get_ollama()
    #: Only when a model answers: with none the job returned at once, yet
    #: still showed "Warming up the filing model" in the bell and Activity on
    #: every launch (scan 2026-10-11).
    try:
        reachable = bool(ollama.is_running())
    except Exception:  # noqa: BLE001 - a probe that fails is "not reachable"
        reachable = False
    model_gate.app_started()
    wait = model_gate.quiet_in()
    if wait:
        #: One timer, not re-armed by a reload.
        if _start_work.timer is None:
            _start_work.timer = bgpool.timer(wait, _start_work, reachable)
    else:
        _start_work(reachable)
    #: Says what it did: `{"status": "ok"}` alone read as a warm model with
    #: none reachable (deep audit 1212 harness row 14).
    return {"status": "ok", "warming": reachable}

def _embedding_coverage(session: Session) -> dict:
    """How many live notes search by meaning can find, out of how many there
    are: the "how well" half of INBOX 431 (3). Two counts on the poll that
    already runs; the space filter applies as it does to every query."""
    from tessellate.repo import graph_layers

    indexed, total = graph_layers.embedding_coverage(session)
    return {"indexed": indexed, "total": total}


def _tools_engine() -> str | None:
    from tessellate.core import extras

    try:
        return "needle" if extras.download_ready("needle") is not None else None
    except Exception:  # noqa: BLE001  # an unreadable extras folder is "not installed"
        logging.getLogger(__name__).debug("_tools_engine: an unreadable extras folder is 'not installed'", exc_info=True)
        return None


def _model_ready(running: bool, installed: list[dict], provider: str, chat_model: str) -> bool:
    """A model can write a reply now. Ollama answers with the name asked for;
    an OpenAI-dialect server answers with what it has loaded, so any model does."""
    return running and bool(installed) and (provider != "ollama" or _name_matches(chat_model, installed))


def _engine_moved(manager, offered: bool) -> dict | None:  # noqa: ANN001
    """The old engine's files, only beside the search offer (complexity seed of `status`)."""
    return manager.semantic_engine_moved() if offered else None


def _semantic_offer(embeddings, config) -> bool:  # noqa: ANN001
    """Whether to ask once about downloading search by meaning (see `status`)."""
    return bool(
        getattr(embeddings, "awaiting_consent", False) and not config.get_preference("semantic_choice_made", False)
    )


def _unreachable_state(ollama, provider: str, running: bool, checking: bool) -> tuple[bool, str | None]:  # noqa: ANN001
    """`(busy, hint)` for a backend that has not answered (see `status`)."""
    if provider == "builtin":  # no address to check, only the two Packages rows (L-chat-873)
        from tessellate.ai import llama_process  # only the person who chose it pays the import

        return False, None if running else llama_process.unready_hint()
    default_url = deps.DEFAULT_BASE_URLS.get(provider, "")
    custom = (ollama.base_url or "").rstrip("/") != default_url.rstrip("/")
    #: A runner busy with a generation or a model load answers late, not
    #: never: a probe that timed out (not refused) says so (audit 1031 HR2).
    busy = not running and not checking and ollama_client.is_quiet(ollama.base_url)
    hint = (
        "The model server did not answer in time. It is probably busy, so it is asked again."
        if busy
        else f"Nothing answered at {ollama.base_url}. Check the address, and that the server is running."
        if not running and custom
        else None
    )
    return busy, hint


def _effective_chat_model(running: bool, installed: list[dict], provider: str, chat_model: str) -> str:
    """The model that answers: the one loaded, when an OpenAI-dialect server lacks the chosen name.
    `served_name` is the answer badge's resolver too, so the header and the badge
    never name two models (deep audit 1212 ai row 14)."""
    if running and provider != "ollama" and installed and not _name_matches(chat_model, installed):
        return jobs.served_name(chat_model, installed)
    return chat_model


def _embedding_ready(manager, embeddings, running: bool) -> bool:  # noqa: ANN001
    """`EmbeddingService.is_ready`, without its own probe of the runner on the
    Ollama backend: this poll already asked (`_installed_state`), and a second
    GET made it wait out the probe timeout whenever the runner was busy loading
    a model (INBOX 1516: `/models/status` 3198 ms, 1,228 ms reproduced)."""
    return running if manager.embedding_backend() == "ollama" else embeddings.is_ready()


def _overridden_count(manager) -> int:  # noqa: ANN001
    return sum(1 for row in manager.feature_rows() if row["overridden"])


def _status_chat_fields(  # noqa: ANN001
    *, ollama, manager, running, installed, checking, busy, unreachable_hint, provider,
    chat_model, is_local, privacy_note, local_only, utility_resolved, utility_reason, resolved_vision,
) -> dict:
    """The chat backend half of /status: reachability, privacy, and the models in use."""
    ready = _model_ready(running, installed, provider, chat_model)
    tools_engine = None if ready else _tools_engine()
    return {
        # Named for Ollama because the whole UI is, and it means "the chat
        # backend is answering", which is the question the pill asks whoever
        # is answering it.
        "ollama_running": running,
        "ollama_busy": busy,
        #: True when nothing has answered yet and the runner is still being
        #: asked (the first seconds after a start): "not known", not "down".
        #: The page keeps what it had and asks again in a moment.
        "ollama_checking": checking,
        #: **A model can answer right now** (INBOX 778, the owner: "agent mode
        #: was still an option when I was on the chat with no ai running").
        #: `ollama_running` only says a server answered; a server up with
        #: nothing installed, or (Ollama) without the chosen chat model, still
        #: cannot write a reply. An OpenAI-dialect server answers with whatever
        #: it has loaded, so any listed model counts there. The Chat tab's
        #: Agent mode gates on this, not on `ollama_running`.
        "model_ready": ready,
        #: What can still call tools with no model (INBOX 725): "needle" when
        #: its extra is on disk (`tool_fallback.for_tools`'s own test, a
        #: folder check, no import), so the Chat tab's Agent mode is greyed
        #: only when nothing could run it.
        "tools_engine": tools_engine,
        #: **The one "is the AI off" verdict** (L643): the runner did not
        #: answer, or no model can write a reply and nothing (Needle) can call
        #: tools. Every gated control reads this through `aiIsOff`, so the
        #: clauses live here once instead of in 28 call sites.
        "ai_off": running is False or (not ready and not tools_engine),
        "unreachable_hint": unreachable_hint,
        # Which dialect is actually in use (§6), so the UI can say so rather
        # than claiming Ollama when the answers came from LM Studio.
        "provider": provider,
        "base_url": "" if provider == "builtin" else ollama.base_url,  # no address to show or type
        "provider_default_base_urls": deps.DEFAULT_BASE_URLS,
        # False means notes leave this machine to be answered. Reported on
        # every poll so the warning persists rather than showing once.
        "is_local": is_local,
        "privacy_note": privacy_note,
        "local_only_ai": local_only,
        # Only Ollama can download a model on request; the others are handed
        # one that is already on disk. The download panel hides itself rather
        # than offering a button that cannot work.
        "supports_pull": ollama.supports_pull(),
        "installed_models": installed,
        "chat_model": chat_model,
        #: What "Small model mode: Auto" resolves to for this model (B56):
        #: True / False, or None when the name carries no size ("no idea",
        #: which the runner treats as off).
        "chat_model_small": jobs.is_small_model(chat_model),
        # None = unknown because Ollama is off (don't warn about nothing)
        "chat_model_installed": _name_matches(chat_model, installed) if running else None,
        #: False on a fresh install that never chose one (the stored default
        #: "llama3.2"): Settings says no model is chosen rather than that the
        #: one it "was running" is gone. The why is the start-up choice's.
        "chat_model_chosen": manager._config.get_preference("chat_model") is not None,
        "chat_model_chosen_why": manager._config.get_preference("chat_model_chosen_why", ""),
        # **The model that actually answers** (owner, packaged app: "it said in
        # the chat header that I had llama3.2 set when it was a completely
        # different model and I didnt even have llama3.2 installed"). An
        # OpenAI-dialect server (llama.cpp, LM Studio, Jan) answers with the
        # model it has loaded whatever name is asked for, so when the
        # configured name is not one it serves, the loaded one is what runs.
        # Ollama has no such fallback: there the configured name stands, and
        # `chat_model_installed` says it will fail.
        "chat_model_effective": _effective_chat_model(running, installed, provider, chat_model),
        # "" means "same as chat model" (utility model).
        "utility_model": manager._config.get_preference("utility_model", ""),
        # What background jobs actually run on, and why (INBOX 277): the
        # stored name above is what the picker shows, and on its own it
        # misreports a notebook with smart model routing off. Also what the
        # "Same as utility model" feature-per-model option (INBOX 430) names
        # as what it currently follows, so the frontend never has to
        # re-derive `ModelManager.utility_model()`'s own logic.
        "utility_model_resolved": utility_resolved,
        "utility_model_reason": utility_reason,
        # "" means "auto-detect" (vision model). The resolved field is what
        # an image-carrying turn would actually use right now, None if
        # nothing installed declares vision and no explicit choice is set, 
        # so Settings can show "auto: currently: llama3.2-vision" rather
        # than making the user guess what auto-detect will do.
        "vision_model": manager.vision_model(),
        "vision_model_resolved": resolved_vision,
        "ocr_model": manager.ocr_model(),
        # Derived from the vision answer rather than resolved again, see
        # `resolve_ocr_model`. Doing both independently walked every installed
        # model twice and pushed this poll past the frontend's 5s abort.
        "ocr_model_resolved": (
            manager.resolve_ocr_model(ollama, installed, vision_fallback=resolved_vision or "")
            if running
            else None
        ),
    }


def _status_search_fields(session, manager, embeddings, running, semantic_offer, pulls) -> dict:  # noqa: ANN001
    """The feature models, embeddings, index and OCR half of /status."""
    return {
        # One row per feature that may run on a model of its own, resolved:
        # the name in use and whether that is this feature's own choice or the
        # role's. Carried on the poll that already runs rather than in a
        # second endpoint, so Settings' list and the inline pickers cannot
        # disagree about what is set.
        "feature_models": manager.feature_rows(),
        #: What the mass reset would clear. The button says the number and
        #: does nothing when it is zero.
        "feature_models_overridden": _overridden_count(manager),
        #: The two sentinel values a feature's select can send back through
        #: `/feature-model` for "Same as chat model" / "Same as utility
        #: model" (INBOX 430), so the frontend never hardcodes a string that
        #: only means something because it happens to match this module's
        #: own constant.
        "feature_model_follow": {"chat": FOLLOW_CHAT_MODEL, "utility": FOLLOW_UTILITY_MODEL, "composer": COMPOSER_ONLY},
        "embedding_backend": manager.embedding_backend(),
        # The Ollama model *setting*, only meaningful on that backend.
        "embedding_model": manager.embedding_model(),
        # What is actually embedding right now, whichever backend that is.
        # The UI used to hard-code the built-in name and was two model
        # changes out of date.
        "active_embedding_model": embeddings.active_model(),
        # The built-in option's own name, whichever backend is active: the
        # built-in radio used to be labelled with `active_embedding_model`,
        # so with Ollama in use it named the Ollama model (owner's
        # screenshot, 0.3.31: "Built-in (recommended): mxbai-embed-large").
        "builtin_embedding_model": embeddings_module.DEFAULT_ST_MODEL,
        # Whether the built-in model's package is here, and whether the
        # one-time install of it is running: the app installs fastembed by
        # itself the first time the built-in model is needed (after a yes),
        # and said so only in the log.
        **_builtin_embedding_install_state(),
        "embedding_ready": _embedding_ready(manager, embeddings, running),
        # Lets the UI tell "still loading" from "failed" (pill fix).
        "embedding_warming": embeddings_module.warmup_running(),
        "embedding_warming_failed": embeddings_module.warmup_failed(),
        "embedding_error": embeddings.last_error,
        #: The one-time offer to download search by meaning: a save wanted it,
        #: nothing is on this computer, and the question is still unanswered.
        "semantic_offer": semantic_offer,
        #: Not downloaded because no one has said yes (the question is open,
        #: or was answered no): off by choice, never shown as an error
        #: (audit 1030 Y2).
        "semantic_off": bool(getattr(embeddings, "awaiting_consent", False)) or (manager.embedding_backend() != "ollama" and bundled.switched_off("semantic")),
        #: It came with the app and was turned off in Settings, Packages: nothing
        #: to install or allow, only to turn on again.
        "semantic_turned_off": bundled.switched_off("semantic"),
        #: Set when the old engine's copy of the model is on this computer:
        #: the one-time question then says the engine moved (semantic-notice.js).
        #: Read only while the question is open: it is a folder listing.
        "semantic_engine_moved": _engine_moved(manager, semantic_offer),
        "reindex": jobs.reindex_status(),
        "embedding_coverage": _embedding_coverage(session),
        #: How the last search found its notes (`search_manager.last_search`).
        "last_search": search_manager.last_search(),
        #: How many notes have arrived or gone in bulk since the index was
        #: last rebuilt: asked for as "suggest rebuilding the search index
        #: upon large changes". The status poll already runs; a second
        #: endpoint for one integer would be a second thing to keep in step.
        "index_stale_notes": deps.index_stale_notes(),
        "index_stale_suggest_at": deps.INDEX_STALE_SUGGEST_AT,
        "pulls": pulls,
        # Reported directly: the local-OCR button ("Read text offline") was
        # always shown enabled, so pressing it without the `tesseract` system
        # binary installed (never automatable the way the pip half is, see
        # core/ocr.py's own module docstring) just silently produced nothing,
        # with no way to tell "it ran and found no text" from "it never ran
        # at all". A `shutil.which` check, cheap enough for every poll.
        #: Any local engine (`ocr.engine`); the key keeps the name the frontend reads.
        "tesseract_available": ocr_probe()[0],
        "ocr_engine": ocr_probe()[1],
    }


@router.get("/status")
def status(session: Session = Depends(get_session)) -> dict:
    """One call that tells the UI everything: is Ollama up, what's
    installed, what's active, and whether any job is running."""
    ollama = _CachedCapabilities(deps.get_ollama())
    manager = deps.get_model_manager()
    embeddings = deps.get_embeddings()

    # is_running() and list_models() both hit Ollama's own /api/tags: 
    # calling both in sequence (as this used to) can take up to 7s (2s + 5s)
    # for one poll, which used to be longer than the frontend's
    # AbortSignal.timeout on this exact call (app.js refreshModelStatus): 
    # since raised from 5s to 8s, but still worth beating rather than
    # trusting that margin. That mismatch read as "AI unavailable" on a
    # backend that is genuinely up but momentarily slow to answer, one
    # round-trip now serves both purposes.
    known, checking = _installed_state(ollama)
    installed = known if known is not None else []
    running = known is not None
    if running:
        #: Seen online: drop the refused and silent marks now (Q11).
        ollama_client.note_online(ollama.base_url)
    pulls = jobs.pull_statuses()
    if running:
        installed, pulls = _installed_after_pulls(ollama, installed, pulls)
        installed = model_digests.annotate(installed)
    chat_model = manager.chat_model()
    utility_resolved, utility_reason = manager.utility_resolution()
    # Resolved once. It walks the installed models asking each whether it can
    # see, which is an HTTP call per model on a cold cache.
    resolved_vision = manager.resolve_vision_model(ollama, installed) if running else None

    config = deps.get_config()
    semantic_offer = _semantic_offer(embeddings, config)
    provider = str(config.get_preference("llm_provider", "ollama") or "ollama")
    # Judged on every status poll, not only when the address is changed. A
    # warning that appears once and vanishes on the next reload is a warning
    # about a condition that has not gone away, and this one is about notes
    # leaving the machine, which is the app's central promise.
    local_only = bool(config.get_preference("local_only_ai", True))
    _, privacy_note, is_local = security.check_backend_url(ollama.base_url)
    privacy_note, is_local = cloud_models.warning(ollama.base_url, chat_model, local_only) or (privacy_note, is_local)

    #: Section 21 row 12: nothing answered, at an address the person set.
    #: The default address unanswered is a server not started ("isn't
    #: running"); a custom one is as likely a typo, so the line names it.
    busy, unreachable_hint = _unreachable_state(ollama, provider, running, checking)

    return {
        **_status_chat_fields(
            ollama=ollama, manager=manager, running=running, installed=installed,
            checking=checking, busy=busy, unreachable_hint=unreachable_hint, provider=provider,
            chat_model=chat_model, is_local=is_local, privacy_note=privacy_note,
            local_only=local_only, utility_resolved=utility_resolved,
            utility_reason=utility_reason, resolved_vision=resolved_vision,
        ),
        **_status_search_fields(session, manager, embeddings, running, semantic_offer, pulls),
    }


#: **The OCR reader question is answered from memory** (INBOX 1662, the owner's lag log:
#: `/models/status` 3287 ms at start-up). Asking it is `shutil.which`, a probe of the
#: Windows install folders and three `find_spec` disk looks, done twice a poll; the answer
#: changes only when something is installed. A poll serves the last answer; one older than
#: this is refreshed on a pool thread for the next. Only the very first poll asks inline.
OCR_PROBE_TTL = 30.0
_ocr_probe_state: dict = {"value": None, "at": 0.0, "refreshing": False}
_ocr_probe_lock = threading.Lock()


def _ocr_probe_ask() -> tuple[bool, str]:
    return bool(ocr.local_available()), ocr.engine_name()


def _ocr_probe_refresh() -> None:
    try:
        value = _ocr_probe_ask()
    except Exception:  # noqa: BLE001  # a failed look keeps the last answer
        logging.getLogger(__name__).info("OCR reader look failed; the last answer stands", exc_info=True)
        value = _ocr_probe_state["value"]
    with _ocr_probe_lock:
        if value is not None:
            _ocr_probe_state["value"] = value
        _ocr_probe_state["at"] = time.monotonic()
        _ocr_probe_state["refreshing"] = False


def ocr_probe() -> tuple[bool, str]:
    """`(a local reader can read, its name)`, remembered for `OCR_PROBE_TTL` seconds."""
    with _ocr_probe_lock:
        value = _ocr_probe_state["value"]
        stale = time.monotonic() - _ocr_probe_state["at"] > OCR_PROBE_TTL
        refresh = value is not None and stale and not _ocr_probe_state["refreshing"]
        if refresh:
            _ocr_probe_state["refreshing"] = True
    if value is None:
        _ocr_probe_refresh()
        return _ocr_probe_state["value"] or (False, "RapidOCR")
    if refresh:
        bgpool.thread("ocr-probe", _ocr_probe_refresh)
    return value


def forget_ocr_probe() -> None:
    with _ocr_probe_lock:
        _ocr_probe_state.update(value=None, at=0.0, refreshing=False)


@router.get("/spec")
def model_spec(name: str = "") -> dict:
    """What the backend says about one model, size, quantisation, window,
    and what it can actually do.

    The app read a context length and nothing else, so Settings, Models could
    not tell you how big a model was, how it was quantised, or whether it
    supports tool calls: which is the first thing worth knowing when "agent
    mode does nothing", and until now was only discoverable by trying it and
    reading the failure.

    `supports_tools` and `supports_thinking` are deliberately tri-state: True,
    False, or null for "this backend doesn't say". Null is not False, an older
    Ollama reports no capability list at all, and rendering its silence as
    "can't use tools" would be a confident lie about a model that works fine.
    """
    client = deps.get_ollama()
    model = name.strip() or deps.get_model_manager().chat_model()
    try:
        return client.model_spec(model)
    except OllamaError as exc:
        logging.getLogger(__name__).warning("model details for %s failed", safe_value(model, 80), exc_info=True)
        raise HTTPException(
            status_code=502,
            detail="Couldn't read that model's details. Check that the AI is running and the model is installed.",
        ) from exc


class SamplingBody(BaseModel):
    """Only the fields the user actually changed.

    Sparse on purpose: see `ai/sampling.py`. Storing a full set the moment the
    panel opens would pin one model's recommendations onto every other model
    the user ever runs, which is the exact failure the auto-detection exists to
    avoid.
    """

    overrides: dict[str, float] = Field(default_factory=dict)


@router.get("/sampling")
def sampling_settings(name: str = "") -> dict:
    """The advanced response settings, and where each value comes from.

    Asked for directly: expose top-k, top-p, repeat penalty and the rest,
    "because different models require different parameters to get the same
    result", and detect the right ones per model if that is possible.

    It is, and without guessing. A GGUF carries its author's recommended
    sampling parameters, Ollama reports them in `/api/show`, and this app was
    already fetching and caching that payload for the context window and the
    capability list while dropping that one field. So `model` below is what the
    model itself asks for, not a table someone maintained by hand.

    `sources` is why this returns more than numbers: "0.6 because this model
    recommends it" and "0.6 because you set it" need different controls beside
    them, and only the second has anything to revert to.
    """
    client = deps.get_ollama()
    model = name.strip() or deps.get_model_manager().chat_model()
    try:
        shown = client.show(model) if hasattr(client, "show") else {}
    except Exception:  # noqa: BLE001  # an unreachable backend is not an error here
        shown = {}
    model_defaults = sampling.parse_model_parameters(shown)
    # Read from settings here rather than through the provider. The provider
    # has its own accessor because every generation path goes through
    # `runtime_options` and threading a settings dict through all of them would
    # mean each one could forget, but this route is *about* the setting, and
    # asking the backend for it would couple a settings screen to whichever
    # client happens to be configured.
    overrides = deps.get_config().get_preference("sampling_overrides", {})
    if not isinstance(overrides, dict):
        overrides = {}
    return {
        "model": model,
        "knobs": sampling.as_dicts(),
        "model_defaults": model_defaults,
        "overrides": overrides,
        "effective": sampling.resolve(model_defaults, None, overrides),
        "sources": sampling.explain(model_defaults, None, overrides),
        # The OpenAI dialect has no endpoint reporting a model's own
        # parameters, and accepts only two of these knobs. Said plainly rather
        # than leaving the panel to imply otherwise.
        "reports_model_defaults": bool(shown),
    }


@router.put("/sampling")
def save_sampling_settings(body: SamplingBody) -> dict:
    """Replace the overrides. An empty dict is how "use the model's own
    recommendations again" is expressed: there is no separate reset route,
    because reset *is* having no override."""
    clean = {
        key: value
        for key, value in body.overrides.items()
        if key in sampling.KNOBS_BY_NAME
    }
    deps.get_config().set_preference("sampling_overrides", clean)
    return {"overrides": clean}


@router.get("/suggested")
def suggested() -> dict:
    """The shortlist, with the real download size wherever we know it.

    Reported: "the approximate sizes for the suggested models are not
    correct" (§35J). They are hand-written: §33 defends the hand-written
    *list* against odysseus's Cookbook, and that argument still holds, but a
    hand-written *number* is a different thing: it goes stale every time a
    publisher re-quantises a tag, and a wrong number is worse than none, since
    it is the figure someone checks their free disk against.

    Two halves, and only one of them is guessable. For a model that is
    installed, the backend knows exactly how many bytes it took, so that
    number replaces the guess and is marked `measured`. For one that is not,
    there is no local source of truth, so the shipped figure is passed
    through and marked `approximate` rather than quietly presented as fact.
    The alternative, asking a registry over the network, is a call this app
    should not make just to draw a settings list.
    """
    #: The status poll's own list, under its budget (INBOX 1415: asked inline
    #: here, a busy runner held the shortlist 4.1s).
    installed: dict[str, int] = {}
    try:
        for model in _installed_or_last_known(deps.get_ollama(), patient=False) or []:
            size = model.get("size")
            if size:
                installed[str(model.get("name", ""))] = int(size)
    except Exception:  # noqa: BLE001  # the backend being off is not an error here
        installed = {}

    #: The card's numbers (INBOX 444): the memory a model asks for, what it is
    #: good at, the group's starting pick, and whether it fits this computer.
    #: Judged on the person's corrected numbers, the memory free now and the
    #: models Ollama holds in memory now (INBOX 904 B67).
    machine = _hardware_profile()
    loaded = _loaded_names()

    def described(kind: str, entry: dict) -> dict:
        entry = model_cards.decorate(
            kind, entry, machine["ram_gb"], machine["free_ram_gb"], machine["vram_gb"],
            loaded=entry["name"].removesuffix(":latest") in loaded,
        )
        real = installed.get(entry["name"])
        if real:
            return {**entry, "size": _human_bytes(real), "size_source": "measured"}
        return {**entry, "size_source": "approximate"}

    return {kind: [described(kind, m) for m in models] for kind, models in SUGGESTED_MODELS.items()}


def _hardware_profile() -> dict:
    return hardware.profile(deps.get_config().get_preference("hardware_override"))


_loaded_state: dict = {"names": set(), "busy": False, "answered": False, "unknown": True}


def _loaded_names() -> set[str]:
    """Models Ollama holds in memory now, without `:latest`; empty when unknown."""
    return loaded_snapshot() or set()


def loaded_snapshot() -> set[str] | None:
    """`_loaded_names`, but None when the backend could not say. Never waits
    past the short budget, so a route that only decorates (Activity's "Stop the
    model", the hardware card) cannot be held by a busy or hung runner (audit
    1029 H5)."""
    #: Under the same short budget as the list: /api/ps is one more call to a
    #: runner that may be busy loading, and "loaded" only tints a card. One
    #: request at a time: a runner that stays slow used to be asked again by
    #: every shortlist poll, a worker held for its whole timeout each time, and
    #: the last answer is served while one is out (INBOX 1426 L1).
    from tessellate.core import jobs

    with _installed_lock:
        busy = _loaded_state["busy"]
        _loaded_state["busy"] = True
    if busy:
        return _loaded_known()
    finished = threading.Event()

    def run() -> None:
        try:
            names = deps.get_ollama().loaded_models()
        except Exception:  # noqa: BLE001  # the backend being off is not an error here
            names = None
        with _installed_lock:
            _loaded_state["unknown"] = names is None
            _loaded_state["names"] = {str(n).removesuffix(":latest") for n in (names or []) if n}
            _loaded_state["busy"] = False
            _loaded_state["answered"] = True
        finished.set()

    try:
        jobs.enqueue("model-poll", run, name="loaded models")
    except Exception:  # noqa: BLE001  # never leave the gate shut behind a job that did not start
        with _installed_lock:
            _loaded_state["busy"] = False
        raise
    #: Waited for only until the first answer is in: after that "loaded" is a
    #: tint on last time's truth, and the shortlist does not pay for it.
    if not _loaded_state["answered"]:
        finished.wait(INSTALLED_REFRESH_BUDGET)
    return _loaded_known()


def _loaded_known() -> set[str] | None:
    with _installed_lock:
        return None if _loaded_state["unknown"] else set(_loaded_state["names"])


class HardwareBody(BaseModel):
    """The person's correction. A missing or null field means "as detected";
    `vram_gb: 0` means "no graphics card"."""

    ram_gb: float | None = Field(default=None, gt=0, le=4096)
    vram_gb: float | None = Field(default=None, ge=0, le=4096)


@router.get("/hardware")
def hardware_memory() -> dict:
    """This computer's memory and graphics, for the cards' fit badges: what was
    detected, the memory free now and the person's correction on top (B67).
    `ram_gb` is None when it is unknown."""
    return {**_hardware_profile(), "models_installed": len(_installed_names()), "models_loaded": len(_loaded_names())}


@router.put("/hardware")
def save_hardware(body: HardwareBody) -> dict:
    """Correct what was detected. Both fields empty puts the detected values back."""
    fixed = {key: value for key, value in body.model_dump().items() if value is not None}
    config = deps.get_config()
    if fixed:
        config.set_preference("hardware_override", fixed)
    else:
        config.unset_preference("hardware_override")
    return hardware_memory()


class InspectBody(BaseModel):
    name: str = Field(max_length=2000)


def _installed_names() -> set[str]:
    #: Through the one bounded, single-flight list (`_installed_state`), never a
    #: live `list_models()`: a hung runner held `/models/hardware` for 5 s.
    try:
        return {m["name"] for m in _installed_or_last_known(deps.get_ollama(), patient=False) or []}
    except Exception:  # noqa: BLE001  # the backend being off is not an error here
        return set()


@router.post("/inspect")
def inspect_model(body: InspectBody) -> dict:
    """Say what a typed model name is before anything is downloaded.

    "Download another model" (Settings, Models): the person types a tag or
    pastes a Hugging Face link and is told what it is, where it comes from and
    whether it is already here. Pure validation, no registry lookup: the app
    draws its settings offline, and a well-formed name that does not exist is
    answered by Ollama itself when the download starts.
    """
    info = model_cards.inspect_model_name(body.name)
    if not info["valid"]:
        return info
    name = info["name"]
    names = _installed_names()
    info["installed"] = name in names or (":" not in name and f"{name}:latest" in names)
    known = next((m for models in SUGGESTED_MODELS.values() for m in models if m["name"] == name), None)
    info["suggested"] = {"size": known["size"], "purpose": known["purpose"]} if known else None
    return info


def _human_bytes(count: int) -> str:
    """Bytes as the size a download dialog would show."""
    if count >= 1_000_000_000:
        return f"{count / 1_000_000_000:.1f} GB"
    return f"{round(count / 1_000_000)} MB"


def _check_can_answer(name: str) -> None:
    """Refuse a model that is not installed, or one that only makes search
    numbers (audit b1: nomic-embed-text "switched instantly" as the chat model)."""
    models = _installed_models(True)
    if not models and not deps.get_ollama().is_running():
        return  # the server went away since it was last asked: nothing to check the name against
    if not _name_matches(name, models):
        raise HTTPException(status_code=400, detail=f"'{name}' isn't available on {_backend_label()}.")
    if _name_matches(name, [m for m in models if m["uses"] == ["embeddings"]]):
        raise HTTPException(
            status_code=400,
            detail=f"“{name}” only makes search numbers, so it cannot answer. Choose it as the search model instead.",
        )


@router.post("/chat-model")
def set_chat_model(body: ChatModelBody, session: Session = Depends(get_session)) -> dict:
    """Switching the chat model applies immediately, no re-index (§6.5)."""
    ollama = deps.get_ollama()
    if not ollama.is_running():
        raise HTTPException(
            status_code=409, detail=f"{_backend_label()} isn't running. Start it and try again."
        )
    _check_can_answer(body.name)
    deps.get_model_manager().set_chat_model(body.name)
    deps.get_config().set_preference("chat_model_chosen_why", "")
    log_action(session, "edited", "preferences", detail=f"chat_model={body.name}")
    session.commit()
    return {"chat_model": body.name}


@router.post("/utility-model")
def set_utility_model(body: UtilityModelBody, session: Session = Depends(get_session)) -> dict:
    """Point background jobs (filing, digest, writing fixes) at a small
    fast model, separate from the chat model. Empty name = use
    the chat model."""
    name = body.name.strip()
    if name and deps.get_ollama().is_running():
        _check_can_answer(name)
    deps.get_model_manager().set_utility_model(name)
    log_action(session, "edited", "preferences", detail=f"utility_model={name or '(chat)'}")
    session.commit()
    return {"utility_model": name}


@router.post("/vision-model")
def set_vision_model(body: VisionModelBody, session: Session = Depends(get_session)) -> dict:
    """Which model an image-carrying chat turn uses. Empty name = auto-detect
    (the first installed model that declares the "vision" capability)."""
    name = body.name.strip()
    if name and deps.get_ollama().is_running():
        _check_can_answer(name)
    deps.get_model_manager().set_vision_model(name)
    log_action(session, "edited", "preferences", detail=f"vision_model={name or '(auto)'}")
    session.commit()
    return {"vision_model": name}


@router.post("/ocr-model")
def set_ocr_model(body: VisionModelBody, session: Session = Depends(get_session)) -> dict:
    """Which model reads text off an image or a rasterised PDF page.

    Empty name falls back to the vision model, and then to auto-detect, see
    `ModelManager.ocr_model` for why reading a page and describing a picture
    deserve separate settings even though both take an image.
    """
    name = body.name.strip()
    if name and deps.get_ollama().is_running():
        _check_can_answer(name)
    deps.get_model_manager().set_ocr_model(name)
    log_action(session, "edited", "preferences", detail=f"ocr_model={name or '(vision)'}")
    session.commit()
    return {"ocr_model": name}


@router.post("/feature-model")
def set_feature_model(
    body: FeatureModelBody, session: Session = Depends(get_session)
) -> dict:
    """Point one feature at its own model, or hand it back to its role.

    Asked for directly: *"allow the user to alter the model they use for that
    specific feature ... allow these to be easily individually altered and
    reset."* One route for every feature, because the features are a table
    (`model_manager.FEATURES`) rather than a list of settings: the next one is
    a row there and needs nothing here.

    The name is checked against what is installed on the same terms
    `/utility-model` uses, and for the same reason: an empty name always
    applies (clearing can never be refused), and a name is only checked when
    the backend is up to be asked.
    """
    name = body.name.strip()
    #: The two `FOLLOW_*` sentinels are not model names (INBOX 430: "Same as
    #: chat model" / "Same as utility model"): checking one against what is
    #: installed would refuse the very setting that means "don't pin this to
    #: an installed name at all, track the other setting instead".
    if name and name not in (*FOLLOW_SENTINELS, COMPOSER_ONLY) and deps.get_ollama().is_running():
        _check_can_answer(name)
    try:
        deps.get_model_manager().set_feature_model(body.feature, name)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    _log_names = {
        FOLLOW_CHAT_MODEL: "(same as chat model)",
        FOLLOW_UTILITY_MODEL: names.plain("(same as {name:backgroundModel|low})"),
        COMPOSER_ONLY: names.plain("({name:withoutModel|low})"),
    }
    log_action(
        session,
        "edited",
        "preferences",
        detail=f"feature_model_{body.feature}={_log_names.get(name, name or '(inherited)')}",
    )
    session.commit()
    return {
        "feature": body.feature,
        "name": name,
        "feature_models": deps.get_model_manager().feature_rows(),
    }


@router.post("/feature-models/reset")
def reset_feature_models(session: Session = Depends(get_session)) -> dict:
    """Hand every feature back to its role, and say how many that was.

    The count is what makes this honest: Settings shows it on the button
    before it is pressed and reports it after, so a reset over nothing reads
    as nothing rather than as a success.
    """
    cleared = deps.get_model_manager().reset_feature_models()
    if cleared:
        log_action(
            session, "edited", "preferences", detail=f"feature models reset ({cleared})"
        )
        session.commit()
    return {"cleared": cleared, "feature_models": deps.get_model_manager().feature_rows()}


@router.post("/provider", dependencies=[Depends(this_computer_only)])
def set_provider(body: ProviderBody, session: Session = Depends(get_session)) -> dict:
    """Point the app at a different chat backend (§6).

    Applies immediately rather than at the next restart, switching backend is
    exactly the moment someone wants to see whether it worked, and "restart the
    app to find out" turns one question into three.

    The probe result is reported, not enforced. A server that is down right now
    is a perfectly reasonable thing to configure, you set the URL, then you
    start LM Studio: so this saves the setting either way and tells the UI
    what it found, rather than refusing a setting that will be correct in
    thirty seconds.
    """
    config = deps.get_config()
    #: The built-in runner has no address to type: it is always this computer (L-chat-873).
    base_url = "" if body.provider == "builtin" else body.base_url.strip()

    # A backend address is a new outbound surface: the server posts the user's
    # notes to whatever it names, on every turn. Private and loopback
    # addresses are the *normal* case here and are allowed, that is the whole
    # product: but the narrow set nobody serves a model from is refused, and
    # a backend that would take notes off this machine is reported rather than
    # blocked. See core.security.check_backend_url.
    effective = base_url or deps.DEFAULT_BASE_URLS.get(body.provider, "")
    allowed, reason, is_local = security.check_backend_url(
        effective, local_only=bool(config.get_preference("local_only_ai", True))
    )
    if not allowed:
        raise HTTPException(status_code=400, detail=reason)

    config.set_preference("llm_provider", body.provider)
    config.set_preference("llm_base_url", base_url)
    if body.api_key is not None:
        config.set_preference("llm_api_key", body.api_key.strip())
    deps.reload_llm_client()

    client = deps.get_ollama()
    running = client.is_running()
    models: list[dict] = []
    if running:
        try:
            models = client.list_models()
        except OllamaError:
            models = []

    log_action(
        session,
        "edited",
        "preferences",
        detail=f"llm_provider={body.provider} base_url={security.without_userinfo(base_url) or '(default)'}",
    )
    session.commit()
    return {
        "provider": body.provider,
        "base_url": "" if body.provider == "builtin" else client.base_url,
        "reachable": running,
        "unreachable_hint": _unreachable_state(client, body.provider, running, checking=False)[1],
        "supports_pull": client.supports_pull(),
        "installed_models": models,
        # False means the notes leave this machine to be answered. The app's
        # headline promise is that they don't, so this is said out loud rather
        # than decided on the user's behalf.
        "is_local": is_local,
        "privacy_note": reason,
    }


@router.post("/jobs/cancel")
def cancel_job(kind: str, name: str = "") -> dict:
    """Quit a stuck or slow background job from Settings, Tasks.
    kind is 'reindex' or 'pull' (with the model name for a pull)."""
    if kind == "reindex":
        stopped = jobs.cancel_reindex()
    elif kind == "pull":
        stopped = jobs.cancel_pull(name)
    else:
        raise HTTPException(status_code=400, detail=f"“{kind}” is not a job that can be cancelled.")
    if not stopped:
        raise HTTPException(status_code=404, detail="That job is not running.")
    return {"cancelling": True, "kind": kind, "name": name}


@router.post("/embedding-backend", dependencies=[Depends(this_computer_only)])
def set_embedding_backend(
    body: EmbeddingBackendBody, session: Session = Depends(get_session)
) -> dict:
    """Switch how notes are embedded: vectors from different models must
    never be compared (§6.5), so every note is embedded again.

    Through `core/embedswitch.py` since INBOX 700: the new set is built
    beside the old one and swapped in whole, so search keeps working on the
    old model until it is complete, rather than falling back to keywords
    for the length of a re-index. The settings change at the swap."""
    if body.backend == "ollama" and not body.model:
        raise HTTPException(status_code=400, detail="Pick an Ollama search model.")
    from tessellate.core import embedmodels, embedswitch

    current = jobs.reindex_status()
    if (current is not None and current["status"] == "running") or embedswitch.status()["running"]:
        raise HTTPException(status_code=409, detail="Your notes are already being made ready for search. Wait for that to finish.")
    manager = deps.get_model_manager()
    if body.backend == "ollama":
        model = str(body.model)
    else:
        # A built-in model is an allowlist repo, never free text.
        from tessellate.core import embedfind

        entry = embedmodels.EMBED_MODELS_BY_REPO.get(body.model or "")
        if entry and entry.one_press:
            model = entry.repo
        elif body.model and embedfind.usable_repo(body.model):
            model = body.model
        else:
            model = manager.embedding_st_model()

    # Switching backend is a fresh start: drop any cached failure so the
    # switch retries right away and the stale error banner clears at once
    # instead of lingering for the retry-cooldown (bug: a fixed install/Ollama
    # still showed the old "search engine problem" until the cooldown lapsed).
    deps.get_embeddings().reset_failure_state()
    started, message = embedswitch.start(embedmodels.backend_name(body.backend), model)
    log_action(
        session,
        "edited",
        "preferences",
        detail=f"embedding switch to {body.backend} {model}: {'started' if started else 'not started'}",
    )
    session.commit()
    return {"reindex_started": started, "message": message}


@router.post("/reindex")
def rebuild_search_index() -> dict:  # noqa: D401  # see the long docstring below
    """Re-embed every note with the current backend, on demand.

    **Until now the only way to rebuild the index was to switch embedding
    backend and switch back.** `set_embedding_backend` above starts a
    re-index because it must, vectors from two models cannot be compared , 
    and that side effect was the *whole* mechanism: nothing else in the app
    could ask for one.

    That matters because a stale index is not always the user's doing. What a
    note's vector is built from is `embedding_text`, and this app has changed
    it: a note's category, tags and attachment text are part of it now, so
    every vector written before that change encodes less than the same note
    would encode today. Reported directly, and it is exactly the shape that
    produces: *"I have a whole category called hobbies but basically none
    came up in the semantic search."* The fix for that shipped; without a way
    to rebuild, it reaches nobody's existing notes.

    Deliberately cheap to offer and safe to run: re-embedding is idempotent,
    the job is the same one `set_embedding_backend` starts, and while it runs
    semantic search falls back to keywords rather than comparing mismatched
    vectors (§6.5). A 409 rather than a second job if one is already going.
    """
    current = jobs.reindex_status()
    if current is not None and current["status"] == "running":
        raise HTTPException(status_code=409, detail="Your notes are already being made ready for search. Wait for that to finish.")
    embeddings = deps.get_embeddings()
    # Same reset as the backend switch: a cached failure from an earlier run
    # would otherwise make a deliberate rebuild sit behind the retry cooldown
    # and look like it did nothing.
    embeddings.reset_failure_state()
    started = jobs.start_reindex(deps.get_db(), embeddings)
    #: Only on a rebuild that actually started: clearing the backlog for a
    #: request that was refused would hide the very thing it counts.
    if started:
        deps.clear_index_stale()
    return {"reindex_started": bool(started)}


@router.post("/delete", dependencies=[Depends(this_computer_only)])
def delete_model(body: PullBody, session: Session = Depends(get_session)) -> dict:
    """Uninstall a model from Ollama to reclaim disk. Refuses to remove a
    model that's currently in use (chat, utility, or Ollama embeddings), so
    the app can't be left pointing at a model that no longer exists."""
    ollama = deps.get_ollama()
    if not ollama.is_running():
        raise HTTPException(
            status_code=409, detail=f"{_backend_label()} isn't running. Start it and try again."
        )
    manager = deps.get_model_manager()
    in_use = {manager.chat_model()}
    if manager._config.get_preference("utility_model", ""):
        in_use.add(manager.utility_model())
    if manager.embedding_backend() == "ollama":
        in_use.add(manager.embedding_model())
    base = body.name.split(":")[0]
    if body.name in in_use or base in {m.split(":")[0] for m in in_use}:
        raise HTTPException(
            status_code=409,
            detail=f"“{body.name}” is in use: switch to another model first, then remove it.",
        )
    try:
        ollama.delete(body.name)
    except OllamaError as exc:
        logging.getLogger(__name__).warning("removing model %s failed", safe_value(body.name, 80), exc_info=True)
        raise HTTPException(
            status_code=502, detail="Couldn't remove that model. Check that the AI is running, then try again."
        ) from exc
    log_action(session, "deleted", "model", detail=body.name)
    session.commit()
    return {"deleted": True, "name": body.name}


@router.post("/pull", dependencies=[Depends(this_computer_only)])
def pull_model(body: PullBody, session: Session = Depends(get_session)) -> dict:
    #: A pasted Hugging Face link becomes ``hf.co/owner/repo:QUANT``, and a name
    #: Ollama could not pull is refused here with the reason, not by a failed
    #: download (`model_cards.inspect_model_name`).
    info = model_cards.inspect_model_name(body.name)
    if not info["valid"]:
        raise HTTPException(status_code=422, detail=info["error"])
    body.name = info["name"]
    if not deps.get_ollama().is_running():
        raise HTTPException(
            status_code=409, detail=f"{_backend_label()} isn't running. Start it and try again."
        )
    if not jobs.start_pull(deps.get_ollama(), body.name):
        raise HTTPException(status_code=409, detail=f"{body.name} is already downloading.")
    log_action(session, "downloaded", "model", detail=body.name)
    session.commit()
    return {"pull_started": True, "name": body.name, "source": info["source"]}
