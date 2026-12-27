"""A hung model stalls nothing (audit 1029 H3, H4).

The fake transport is a real local socket server that answers `/api/tags` and
then never answers `/api/chat`: the "chathang" mode of the audit, where the
request has no response object to close and only the socket can end it.
"""

from __future__ import annotations

import traceback
import json
import socket
import threading
import time

import pytest
from fastapi.testclient import TestClient

from tessellate.ai import ollama_client, provider_http
from tessellate.core import activity, deadline, deps, jobs


class HangingModel:
    """Accepts connections; answers `/api/tags`; holds any other request open
    until the client closes it, and counts how many it saw closed."""

    def __init__(self, answer_tags: bool = True) -> None:
        self.answer_tags = answer_tags
        self.server = socket.socket()
        self.server.bind(("127.0.0.1", 0))
        self.server.listen(8)
        self.url = f"http://127.0.0.1:{self.server.getsockname()[1]}"
        self.closed_by_client = 0
        self.held = 0
        #: Set when a request is held and when a client closes one: the tests
        #: wait on these, not on a wall-clock poll a loaded runner can miss.
        self.holding = threading.Event()
        self.client_closed = threading.Event()
        self._stop = False
        self._held: list[socket.socket] = []
        threading.Thread(target=self._accept, daemon=True).start()

    def _accept(self) -> None:
        while not self._stop:
            try:
                conn, _ = self.server.accept()
            except OSError:
                return
            threading.Thread(target=self._serve, args=(conn,), daemon=True).start()

    def _serve(self, conn: socket.socket) -> None:
        data = b""
        conn.settimeout(10)
        try:
            while b"\r\n\r\n" not in data:
                chunk = conn.recv(4096)
                if not chunk:
                    return
                data += chunk
            if self.answer_tags and data.startswith(b"GET /api/tags"):
                body = json.dumps({"models": [{"name": "m"}]}).encode()
                conn.sendall(b"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: %d\r\n\r\n" % len(body) + body)
                return
            self.held += 1
            self.holding.set()
            #: Held until the client closes it, however long (L-general-70): a fake
            #: that let go after its own 10 s would end an uncut call inside the guard.
            conn.settimeout(None)
            self._held.append(conn)
            while True:
                chunk = conn.recv(65536)  # the rest of the body, then silence
                if not chunk:
                    self.closed_by_client += 1
                    self.client_closed.set()
                    return
        except OSError:
            self.closed_by_client += 1
            self.client_closed.set()
        finally:
            conn.close()

    def close(self) -> None:
        self._stop = True
        self.server.close()
        for conn in self._held:
            try:
                conn.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass  # the client already hung up, so nothing is left to wake


@pytest.fixture()
def hanging():
    model = HangingModel()
    yield model
    model.close()


#: Only a guard against a hung test, never a speed claim: the deadline claims
#: are outcomes (the model is still held when the answer comes back).
HANG_GUARD = 30.0


def _answered(call):  # noqa: ANN001, ANN202
    """The call's result, from a thread that must finish inside the guard."""
    out: list = []
    worker = threading.Thread(target=lambda: out.append(call()), daemon=True)
    worker.start()
    worker.join(HANG_GUARD)
    assert out, "the call waited on the held model"
    return out[0]


def _seen(event: threading.Event) -> bool:
    return event.wait(HANG_GUARD)



@pytest.fixture()
def causes(monkeypatch):
    """Why a call ended, not how long it took (L-general-70). `fired` holds the
    seconds of each route deadline that went off (the route's own timer, so its
    budget is the table's number); `cut` holds each model call the flag cut.
    A route that answered while its model was held, with its deadline fired and
    the call cut, answered on its deadline: the held model never lets go."""
    fired: list[float] = []
    cut: list[str] = []

    real_timer = jobs.timer

    def timer(seconds, fn, *args, **kwargs):  # noqa: ANN001, ANN002, ANN003, ANN202
        def go():
            fired.append(seconds)
            fn()

        return real_timer(seconds, go, *args, **kwargs)

    #: The deadline's timer comes from `jobs.timer` (L-general-1631, the one home for timers).
    monkeypatch.setattr(jobs, "timer", timer)
    real = provider_http._send

    def send(method, url, kwargs):  # noqa: ANN001, ANN202
        try:
            return real(method, url, kwargs)
        except provider_http.Cancelled:
            cut.append(url)
            raise
        except provider_http.RequestException:
            # Any other ending of a held call is the model letting go (its 10 s
            # socket guard): a route that waited for it. The app's own mm- threads
            # (jobs, late filing) are not the route.
            if not threading.current_thread().name.startswith("mm-"):
                waited.append(url)
            raise

    waited: list[str] = []
    monkeypatch.setattr(provider_http, "_send", send)
    yield fired, cut, waited



def test_stop_cuts_a_call_still_waiting_for_the_first_byte(hanging):
    event = activity.StopEvent()
    job = activity.Job("generation", "t", None, True, None, event)
    # Stop is pressed once the model holds the call, and the call ends as
    # Cancelled, not on its own 60 s read timeout (L-general-70).

    def press_stop():  # named, not a lambda using a None result: CodeQL's implicit-None query timed out on that shape (as 1ef1937ef)
        if _seen(hanging.holding):
            event.set()

    threading.Thread(target=press_stop, daemon=True).start()
    with activity.bind(job), pytest.raises(provider_http.Cancelled):
        provider_http.post(f"{hanging.url}/api/chat", json={"x": 1}, stream=True, timeout=(3, 60))
    assert _seen(hanging.client_closed) and hanging.closed_by_client == 1


def test_a_call_with_no_flag_is_the_plain_request_path(hanging, monkeypatch):
    seen = []
    monkeypatch.setattr(provider_http.requests, "request", lambda method, url, **kw: seen.append((method, url)) or "r")
    assert provider_http.post("http://x/y") == "r" and seen == [("POST", "http://x/y")]


def test_one_table_names_every_deadline():
    assert deadline.seconds_for("POST", "/drafts/title") is not None
    assert deadline.seconds_for("post", "/help/ask") == deadline.DEADLINES[("POST", "/help/ask")]
    assert deadline.seconds_for("POST", "/chat/stream") is None
    assert all(0 < seconds <= 60 for seconds in deadline.DEADLINES.values())


def test_a_utility_route_answers_within_its_deadline_and_cuts_the_model(app_state, hanging, monkeypatch, causes):
    from tessellate.api.app import create_app

    monkeypatch.setitem(deadline.DEADLINES, ("POST", "/drafts/title"), 0.6)
    deps.override_ai(ollama=ollama_client.OllamaClient(base_url=hanging.url))
    api = TestClient(create_app())
    fired, cut, waited = causes
    response = api.post("/drafts/title", json={"draft": "A draft about the garden and the spring plan."})
    assert response.status_code == 200 and response.json()["title"] == ""
    assert 0.6 in fired and cut and not waited
    assert hanging.held >= 1 and _seen(hanging.client_closed)


def test_a_route_with_no_fallback_answers_504_after_its_deadline(app_state, hanging, monkeypatch):
    from tessellate.api.app import create_app
    from tessellate.api import routes_drafts
    from tessellate.ai.provider import ProviderError

    monkeypatch.setitem(deadline.DEADLINES, ("POST", "/drafts/title"), 0.5)

    def no_fallback(draft, manager, ollama):  # noqa: ANN001
        try:
            ollama.chat("m", [{"role": "user", "content": draft}])
        except ollama_client.OllamaError as exc:
            raise ProviderError(str(exc)) from exc

    monkeypatch.setattr(routes_drafts.drafter, "suggest_title", no_fallback)
    deps.override_ai(ollama=ollama_client.OllamaClient(base_url=hanging.url))
    api = TestClient(create_app(), raise_server_exceptions=False)
    response = api.post("/drafts/title", json={"draft": "A draft"})
    assert response.status_code == 504 and response.json()["code"] == "model_slow"


def test_a_stopped_chat_stream_ends_and_the_model_sees_the_close(app_state, hanging):
    event = activity.StopEvent()
    client = ollama_client.OllamaClient(base_url=hanging.url)
    seen = []

    def run() -> None:
        job = activity.Job("generation", "t", None, True, None, event)
        with activity.bind(job):
            try:
                list(client.chat_stream("m", [{"role": "user", "content": "hi"}]))
            except ollama_client.OllamaError as exc:
                seen.append(exc)

    worker = threading.Thread(target=run)
    worker.start()
    assert _seen(hanging.holding) and hanging.held == 1
    event.set()
    worker.join(HANG_GUARD)
    assert not worker.is_alive() and seen
    assert _seen(hanging.client_closed) and hanging.closed_by_client == 1


def test_a_closed_browser_sets_the_flag(app_state, monkeypatch):
    import asyncio

    class Gone:
        scope = {"route": type("R", (), {"path": "/drafts/title"})()}
        method = "POST"
        state = type("S", (), {})()
        url = type("U", (), {"path": "/drafts/title"})()

        async def is_disconnected(self) -> bool:
            return True

    monkeypatch.setattr(deadline, "WATCH_SECONDS", 0.01)

    async def go() -> bool:
        guard = deadline.guard(Gone())
        await guard.__anext__()
        flag = deadline.current()
        await asyncio.sleep(0.1)
        fired = flag.is_set()
        await guard.aclose()
        return fired

    assert asyncio.run(go())


@pytest.fixture()
def silent():
    """The audit's `hang` mode: accepts every connection, answers none."""
    model = HangingModel(answer_tags=False)
    yield model
    model.close()


#: The provider calls that reach the runner. A decorating route may only ask
#: them from a probe or list thread of its own (`backend_hint`, `models-list`,
#: the model manager's jobs), never on the thread serving the request.
_NETWORK = {
    "show", "capabilities", "is_running", "loaded_models", "unload", "list_models", "pull",
    "delete", "chat", "chat_stream", "chat_tools_stream", "chat_tools", "embed",
}
_OFF_REQUEST = ("backend probe", "models-list", "mm-job-")


class _Recorded(ollama_client.OllamaClient):
    """The real client against the silent runner, noting which thread made each call."""

    def __init__(self, base_url: str) -> None:
        super().__init__(base_url=base_url)
        self.calls: list[tuple[str, str]] = []

    def __getattribute__(self, name):  # noqa: ANN001, ANN204
        attr = super().__getattribute__(name)
        if name not in _NETWORK:
            return attr
        calls = super().__getattribute__("calls")

        def call(*args, **kwargs):  # noqa: ANN002, ANN003, ANN202
            calls.append((name, threading.current_thread().name))
            return attr(*args, **kwargs)

        return call


class _HeldProbe(ollama_client.OllamaClient):
    """A backend whose liveness probe never returns until released."""

    def __init__(self) -> None:
        super().__init__(base_url="http://127.0.0.1:9")
        self.release = threading.Event()
        self.callers: list[str] = []

    def is_running(self) -> bool:
        self.callers.append(threading.current_thread().name)
        self.release.wait(HANG_GUARD)
        return True


def test_the_tensions_route_answers_while_the_backend_probe_is_still_held(app_state):
    """No wall clock: the route answers twice while the only probe is still
    blocked, the probe ran on its own thread, and nothing past the probe ran."""
    from tessellate.api.app import create_app

    held = _HeldProbe()
    deps.override_ai(ollama=held)
    readied = []
    # Counted only from the route: the after-unlock tidy warm-up (L-general-1112) reads the same
    # flag on its own thread, and that read is not the route running past its probe.
    deps.get_embeddings().is_ready = lambda: readied.extend(
        1 for f in traceback.extract_stack() if f.filename.endswith("routes_entries_relations.py")
    ) or True
    api = TestClient(create_app())
    try:
        for _ in range(2):
            response = api.get("/entries/tensions")
            assert response.status_code == 200 and response.json()["status"] == "no_model"
        assert not held.release.is_set()
        assert held.callers == ["backend probe"] and readied == []
    finally:
        held.release.set()


def test_decorating_routes_do_not_wait_on_a_silent_backend(app_state, silent):
    """Intent, not a wall clock: no call to the silent runner is made on the
    request's own thread (CI 137088970825: `/embedding-models/choices` probed
    there and waited the 1 s probe read once the quiet mark lapsed)."""
    from tessellate.api.app import create_app

    client = _Recorded(silent.url)
    deps.override_ai(ollama=client)
    api = TestClient(create_app())
    paths = [
        "/models/hardware", "/activity", "/embedding-models/choices", "/entries/tensions",
        "/insights/greeting", "/support-bundle",
    ]
    for _ in range(2):  # the second pass is the steady state, with every cache warm
        for path in paths:
            client.calls.clear()
            assert api.get(path).status_code == 200, path
            on_request = [call for call in client.calls if not call[1].startswith(_OFF_REQUEST)]
            assert on_request == [], (path, on_request)


def test_the_searxng_status_does_not_wait_on_a_docker_that_hangs(app_state, monkeypatch):
    from tessellate.api.app import create_app
    from tessellate.api import routes_websearch
    from tessellate.search import searxng_manager

    release = threading.Event()
    answered = threading.Event()

    def docker_available() -> bool:
        release.wait(HANG_GUARD)
        answered.set()
        return False

    monkeypatch.setattr(searxng_manager, "docker_available", docker_available)
    monkeypatch.setattr(routes_websearch, "STATUS_BUDGET", 0.1)
    api = TestClient(create_app())
    # The app's first request pays its own start-up; on a loaded CI runner that
    # alone was 2.3 s, so it is paid before the timed one (any route will do).
    api.get("/health")
    # Held by an event, not timed (L-general-70): the route answered while the
    # docker probe was still held.
    first = api.get("/websearch/searxng/status")
    assert first.status_code == 503 and not answered.is_set()
    release.set()
    assert _seen(answered)
    # The probe has answered; its result is stored a moment after it returns.
    for _ in range(600):
        if api.get("/websearch/searxng/status").status_code == 200:
            break
        time.sleep(0.05)
    else:
        pytest.fail("the stored probe answer never reached the route")
    # The stored answer is served while a fresh probe is held again.
    release.clear()
    answered.clear()
    try:
        second = api.get("/websearch/searxng/status")
        assert second.status_code == 200 and not answered.is_set()
    finally:
        release.set()


def test_the_non_streaming_chat_answers_after_its_deadline_and_cuts_the_model(app_state, hanging, monkeypatch, causes):
    """Audit 1031 HR3: `POST /chat` waited the hung runner's whole 25 s."""
    from tessellate.api.app import create_app

    assert deadline.seconds_for("POST", "/chat") == 60.0
    monkeypatch.setitem(deadline.DEADLINES, ("POST", "/chat"), 0.6)
    api = TestClient(create_app(), raise_server_exceptions=False)
    # The note is filed before the held model is set: its filing call, held
    # until the fake's socket timeout, reads as a refusal and marks the server
    # down, and /chat then answers from the notes without asking the model.
    api.post("/entries", json={"content": "The sourdough starter needs feeding every morning."})
    deps.override_ai(ollama=ollama_client.OllamaClient(base_url=hanging.url))
    assert ollama_client.OllamaClient(base_url=hanging.url).is_running()
    fired, cut, waited = causes
    for seen in causes:
        seen.clear()  # the filing above refused fast on no model: only /chat counts
    # The route's 0.6 s deadline goes off once the model holds one of its
    # calls, not before: on a slow runner /chat's own setup can outlast 0.6 s,
    # and the cut then lands before any call reaches the model (PR 333 CI,
    # py3.11, held == 0). The budget is unchanged; only its start is fixed.
    counting = jobs.timer

    def chat_held_first(seconds, fn, *args, **kwargs):  # noqa: ANN001, ANN002, ANN003, ANN202
        def go(*a, **k):  # noqa: ANN002, ANN003, ANN202
            if seconds == 0.6:
                _seen(hanging.holding)
            return fn(*a, **k)

        return counting(seconds, go, *args, **kwargs)

    monkeypatch.setattr(jobs, "timer", chat_held_first)
    # Which answer calls the route itself made (not the app's mm- jobs, nor the
    # status probe): under load the route can answer from the notes alone after
    # its deadline fired, with no model call to cut (PR 333 CI, py3.12).
    asked: list[str] = []
    counted = provider_http._send

    def spy(method, url, kwargs):  # noqa: ANN001, ANN202
        if not threading.current_thread().name.startswith("mm-") and url.endswith(("/api/chat", "/api/generate")):
            asked.append(url)
        return counted(method, url, kwargs)

    monkeypatch.setattr(provider_http, "_send", spy)
    response = api.post("/chat", json={"question": "what did I write about the starter", "use_tools": False})
    assert response.status_code in (200, 504), response.text[:200]
    # The route asked the model, its deadline cut the call, and it never
    # waited for the held model to let go.
    assert asked and cut and 0.6 in fired and not waited
    assert bool(asked) == bool(cut)
    assert hanging.held >= 1 and _seen(hanging.client_closed)
    #: L-chat-7739: it was up and too slow, and the words say that.
    said = response.json().get("ai_response", "")
    assert "isn't running" not in said and "is not running" not in said and "Ollama" not in said, said


def test_a_probe_already_out_is_not_waited_on_again(monkeypatch):
    """No wall clock: while one probe is held, a second call returns the last
    answer without waiting; only the call that started the probe waits."""
    from types import SimpleNamespace

    from tessellate.ai import backend_hint

    waits = []

    class _Counted(threading.Event):
        def wait(self, timeout=None):  # noqa: ANN001, ANN201
            waits.append(timeout)
            return super().wait(0)

    release, started = threading.Event(), []  # made before the spy: it really holds
    #: Its own namespace, not `threading` itself: Thread.start waits on an Event too.
    monkeypatch.setattr(backend_hint, "threading", SimpleNamespace(Event=_Counted, Lock=threading.Lock))
    latest = backend_hint.Latest(False)

    def probe():  # noqa: ANN202
        started.append(1)
        release.wait(HANG_GUARD)
        return True

    try:
        assert latest.get(probe) is False
        assert latest.get(probe) is False
        assert len(waits) == 1 and started == [1]
    finally:
        release.set()


@pytest.mark.parametrize(
    ("route", "body", "status"),
    [
        ("/personas/suggest-thinking-words", {"name": "Ada", "prompt": "A calm guide."}, 200),
        ("/chat/compress", {"history": [{"question": "q", "answer": "a"}]}, 503),
    ],
)
def test_a_summary_and_thinking_words_answer_within_their_deadline(app_state, hanging, monkeypatch, causes, route, body, status):
    """Deep audit 1212 harness row 10: both waited out the slow model's 25 s."""
    from tessellate.api.app import create_app

    assert deadline.seconds_for("POST", route)
    monkeypatch.setitem(deadline.DEADLINES, ("POST", route), 0.6)
    deps.override_ai(ollama=ollama_client.OllamaClient(base_url=hanging.url))
    api = TestClient(create_app(), raise_server_exceptions=False)
    response = api.post(route, json=body)
    fired, cut, _waited = causes
    assert response.status_code == status, response.text
    assert 0.6 in fired and cut
