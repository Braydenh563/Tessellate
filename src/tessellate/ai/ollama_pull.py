"""A model download as a stream a caller can stop (L-chat-812, L-chat-813).

The socket is read on a helper thread, so the generator wakes every `PULL_BEAT`
seconds even while Ollama is silent and yields `{"idle": seconds}`: the caller
sees a Stop and shows that nothing has arrived. Closing the generator closes
the connection, quiet or not."""

from __future__ import annotations

import json
import queue
import threading
import time
from collections.abc import Iterator

from tessellate.ai import provider_http as requests
from tessellate.core import egress, jobs
from tessellate.ai.provider import ProviderError as OllamaError

#: How often a download that has gone quiet wakes its reader.
PULL_BEAT = 1.0


def stream(base_url: str, name: str) -> Iterator[dict]:
    lines: queue.Queue = queue.Queue()
    stop = threading.Event()
    open_response: list = []
    #: On `jobs.thread` like every background thread (the thread lints add no module): Stop reaches it by `stop`.
    jobs.thread("pull-reader", lambda: _read(base_url, name, lines, stop, open_response), stop=stop.set)
    quiet_since = time.monotonic()
    try:
        while True:
            try:
                kind, value = lines.get(timeout=PULL_BEAT)
            except queue.Empty:
                yield {"idle": int(time.monotonic() - quiet_since)}
                continue
            quiet_since = time.monotonic()
            if kind == "end":
                return
            if kind == "error":
                raise OllamaError(f"Downloading '{name}' failed: {value}") from value
            yield value
    finally:
        stop.set()
        for response in open_response:
            response.close()


@egress.labelled(lambda base_url, name, *a, **k: f"Downloading a model through your model server: {egress.short(name)}")
def _read(base_url: str, name: str, lines: queue.Queue, stop: threading.Event, open_response: list) -> None:
    try:
        with requests.post(
            f"{base_url}/api/pull",
            json={"name": name},
            stream=True,
            #: No total timeout (a multi-GB download takes what it takes),
            #: but a connection silent for five minutes is dead: it froze
            #: the progress bar for good (audit 1028 E39). Ollama's
            #: slowest quiet step, the digest check, is well inside it.
            timeout=(10, 300),
        ) as response:
            open_response.append(response)
            response.raise_for_status()
            for line in response.iter_lines():
                if stop.is_set():
                    return
                if line:
                    lines.put(("line", json.loads(line)))
        lines.put(("end", None))
    #: AttributeError: closing the response under a read leaves urllib3 reading None, which is what Stop does.
    except (requests.RequestException, ValueError, OSError, AttributeError) as exc:
        if not stop.is_set():
            lines.put(("error", exc))
