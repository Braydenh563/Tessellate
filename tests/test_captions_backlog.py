"""Source text: the page's two functions are lifted from captions.js and run in node, as the file wraps them; the session is driven directly.

A slow helper must cost time, never words (LEDGER L-world-class-964).

Measured with the helper answering in 2 s: the page held every chunk until the
last one was answered and sent at most 1.5 s of audio a time, so it fell 4 s
behind at 10 s and 10 s behind at 40 s, without end. And the server, asked for
the last 6 s only, dropped what was older, and at Stop never read the last
words. These drive the session with a helper that is still busy when more audio
arrives, and the page's own send and stop in node against a reply that waits.
"""

from __future__ import annotations

import array
import json
import shutil
import subprocess
import threading
from pathlib import Path

import pytest
from tessellate.ai import captions
from tests import _js_scope

ROOT = Path(__file__).resolve().parents[1]
JS = _js_scope.unwrapped((ROOT / "frontend" / "js" / "captions.js").read_text(encoding="utf-8"))


def _voice(ms: int, level: int = 4000) -> bytes:
    """`ms` of a loud square wave; the level marks which stretch it was."""
    return array.array("h", [level, -level] * (ms * 8)).tobytes()


def _levels(pcm: bytes) -> set[int]:
    samples = array.array("h")
    samples.frombytes(pcm)
    return {abs(s) for s in samples}


def test_audio_that_arrives_while_a_line_closes_is_read_in_the_next_one(monkeypatch):
    session = captions.Session()
    sent: list[bytes] = []

    def helper(pcm, audio_ctx=0):
        sent.append(pcm)
        if len(sent) == 1:  # the helper is slow: two more chunks arrive meanwhile
            session.feed(_voice(500, level=7000))
            session.feed(_voice(500, level=7000))
        return f"line {len(sent)}"

    monkeypatch.setattr(captions, "infer", helper)
    session.feed(_voice(6000))  # a full window: this call closes the line
    session.feed(_voice(100, level=7000))
    assert session.lines[0] == "line 1"
    assert len(sent) == 2
    loud = array.array("h")
    loud.frombytes(sent[1])
    assert sum(1 for s in loud if abs(s) == 7000) == 1100 * 16, "audio that came during the call was thrown away"


def test_a_backlog_longer_than_one_window_is_read_whole(monkeypatch):
    sent: list[bytes] = []
    monkeypatch.setattr(captions, "infer", lambda pcm, audio_ctx=0: sent.append(pcm) or "words")
    session = captions.Session()
    session.feed(_voice(3000, level=1000) + _voice(6000))
    assert len(sent[0]) == 9000 * captions.BYTES_PER_MS
    assert 1000 in _levels(sent[0]), "the start of the backlog was dropped"


def test_stop_reads_the_words_still_waiting(monkeypatch):
    monkeypatch.setattr(captions, "infer", lambda pcm, audio_ctx=0: "the last words")
    session = captions.Session()
    session.feed(_voice(400))  # under STEP_MS: no call yet
    assert session.transcript() == ""
    session.flush()
    assert session.transcript() == "the last words"


def test_stop_waits_for_a_helper_still_starting(monkeypatch):
    """A short dictation stopped before the model was loaded lost every word."""
    up = threading.Event()
    monkeypatch.delenv("TESSELLATE_CAPTIONS_URL", raising=False)
    monkeypatch.setattr(captions.captions_process, "url", lambda: "")
    monkeypatch.setattr(captions, "_own_helper", lambda: up.wait(5) and "http://127.0.0.1:1")
    monkeypatch.setattr(captions, "infer", lambda pcm, audio_ctx=0: "said early")
    session = captions.Session()
    captions._warm(session)
    session.feed(_voice(2000))
    assert session.warming
    stop = threading.Thread(target=session.flush)
    stop.start()
    up.set()
    stop.join(10)
    assert session.transcript() == "said early"


def test_stop_says_that_words_were_heard_and_could_not_be_read(monkeypatch):
    """A helper that never came up made Stop say "Nothing was said"."""
    monkeypatch.setattr(captions, "infer", lambda pcm, audio_ctx=0: pytest.fail("no helper to ask"))
    session = captions.Session()
    session.warming = True
    session.feed(_voice(2000))
    session.warming, session.warm_error = False, captions.CaptionsError("The captions helper didn't start.")
    session.warmed.set()
    session.flush()
    assert session.transcript() == "" and session.unread == "The captions helper didn't start."

    def fails(pcm, audio_ctx=0):
        raise captions.CaptionsError("The captions helper stopped.")

    monkeypatch.setattr(captions, "infer", fails)
    late = captions.Session()
    late.warming = True
    late.feed(_voice(2000))
    late.warming = False
    late.warmed.set()
    late.flush()
    assert late.unread == "The captions helper stopped."

    silent = captions.Session()
    silent.warm_error = captions.CaptionsError("The captions helper didn't start.")
    silent.flush()
    assert silent.unread == ""


def test_the_page_says_why_nothing_was_saved():
    stop = _block("async function stopLiveCaptions()")
    assert stop.count("captionUnread(done.error)") == 2  # a dictation's Stop and a captions note's
    assert "Nothing was said, so nothing was saved." in stop


def _block(start: str) -> str:
    begin = JS.index(start)
    return JS[begin : JS.index("\n}\n", begin) + 3]


def test_the_page_keeps_sending_while_one_chunk_is_out_and_sends_the_rest_at_stop():
    node = shutil.which("node")
    if not node:  # pragma: no cover
        pytest.skip("node is not available")
    script = (
        "const CAPTION_SEND_EVERY_MS = 250, CAPTION_MAX_SAMPLES = 24000;\n"
        + _block("function captionPost(")
        + _block("async function captionSendNext()")
        + _block("async function stopLiveCaptions()")
        + """
const captionRun = { id: "run", pending: [], sending: 0, save: false, into: null, timing: [] };
const captionTranslate = { on: false };
const calls = [], waiting = [];
function apiJson(url, opts) {
  calls.push([url.split("/").pop(), opts.body.byteLength || 0]);
  if (url.endsWith("/stop")) return Promise.resolve({ text: "kept" });
  return new Promise((r) => waiting.push(() => r({ running: "", lines: [], count: 0, elapsed_ms: 0 })));
}
const block = () => captionRun.pending.push(new Int16Array(4000));
function captionRelease() { captionRun.pending = []; }
function captionRunMerge() {} function captionTranslatePump() {} function captionPaint() {}
const performance = { now: () => 0 }, requestAnimationFrame = () => {}, $ = () => ({ classList: { toggle() {}, add() {} } });
(async () => {
  block(); captionSendNext();
  block(); captionSendNext();
  block(); captionSendNext();
  const whileOut = calls.length;
  block();
  const done = stopLiveCaptions();
  setTimeout(() => waiting.splice(0).forEach((f) => f()), 5);
  setTimeout(() => waiting.splice(0).forEach((f) => f()), 30);
  await done;
  process.stdout.write(JSON.stringify({ whileOut, calls }));
})();
"""
    )
    out = subprocess.run([node, "-e", script], capture_output=True, text=True, timeout=60, check=False)
    assert out.returncode == 0, out.stderr
    got = json.loads(out.stdout)
    assert got["whileOut"] == 2, "a second chunk goes while the first is being read, a third waits"
    assert got["calls"][-1][0] == "stop"
    assert sum(size for name, size in got["calls"] if name == "audio") == 4 * 8000, "audio was dropped at Stop"
