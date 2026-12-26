"""A model call made on a thread a request started is named for the request, not 'The app started it' (L-chat-559).

`jobs.future` / `jobs.thread` start a daemon thread, which has no request scope and no bound run, so the dashboard
greeting (`GET /insights/greeting`) and the day's rewording logged 'AI request to <model>' with origin app and the
stock why 'The app started it to do something else you asked for' (core/jobruns.py ORIGIN_WHY). Measured with a fake
provider: before, origin 'app' and that why; after, the request's purpose, origin 'you' and its why.
"""

from __future__ import annotations

from tessellate.core import jobruns, jobs
from tessellate.core.jobruns_calls import model_call


class _Fake:
    name = "fake"

    @model_call
    def chat(self, model, messages, mode=None):  # noqa: ANN001, ANN201
        return {"message": {"content": "hi"}}


def _rows():  # noqa: ANN202
    return [row for row in jobruns.finished() if row["kind"] == "ai-call"]


def test_a_thread_started_inside_a_request_names_the_request():
    jobruns.clear_finished()
    #: A request the person made; the dashboard greeting was the example until L-chat-811 made it the app's own.
    scope = {"type": "http", "path": "/improve", "method": "POST"}
    with jobruns.for_request(scope):
        jobs.future("improve", lambda: _Fake().chat("llama3.2", [])).result(timeout=5)
    (row,) = _rows()
    assert row["title"] == "Improve writing"
    assert row["origin"] == "you" and row["why"] == "Your request needed the model."


def test_a_thread_started_inside_a_run_adds_its_lines_to_that_run():
    jobruns.clear_finished()
    with jobruns.started_by("schedule", "It was due."), jobruns.job_run("pass") as run:
        jobs.future("side", lambda: _Fake().chat("llama3.2", [])).result(timeout=5)
        assert any("llama3.2 answered" in line["text"] for line in run.lines())
    assert not _rows(), "the call is a line on the pass, not a run of its own"


def test_a_thread_with_nothing_to_carry_still_logs_its_call():
    jobruns.clear_finished()
    jobs.future("alone", lambda: _Fake().chat("llama3.2", [])).result(timeout=5)
    (row,) = _rows()
    assert row["origin"] == "app"


def test_a_model_served_from_a_file_is_named_without_its_path():
    """The status bar said "AI request to /home/.../qwen2.5-1.5b-instruct-q4_k_m.gguf" (seen in the running app, 2026-12-26)."""
    for served, said in [("/models/qwen2.5-1.5b-instruct-q4_k_m.gguf", "qwen2.5-1.5b-instruct"), (r"C:\m\Llama-3.2-3B.gguf", "Llama-3.2-3B"),
                         ("hf.co/org/model:Q4", "hf.co/org/model:Q4"), ("llama3.2", "llama3.2")]:
        jobruns.clear_finished()
        _Fake().chat(served, [])
        assert _rows()[0]["title"] == f"AI request to {said}"
