"""A stand-in for `ai/llama_helper.py` in tests (L-chat-873): the real helper's
HTTP dialect (`llama_helper.serve`) with a canned engine instead of llama.cpp.

    python tests/_fake_llama_helper.py [--exit-now]

Prints its port first, like the helper; `--exit-now` exits before that, a
helper that crashes on start.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from tessellate.ai import llama_helper  # noqa: E402


def complete(arguments: dict, stream: bool):  # noqa: ANN201
    last = str(arguments["messages"][-1].get("content") or "")
    text = f"echo: {last}"
    if last == "die":  # a crash mid-answer: some words, then the process is gone
        def broken():
            yield {"choices": [{"index": 0, "delta": {"content": "half "}}]}
            os._exit(9)

        return broken()
    if stream:
        return iter([
            {"choices": [{"index": 0, "delta": {"content": text}, "finish_reason": None}]},
            {"choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]},
        ])
    return {"choices": [{"index": 0, "message": {"role": "assistant", "content": text}, "finish_reason": "stop"}]}


if __name__ == "__main__":
    if "--exit-now" in sys.argv:
        raise SystemExit(3)
    llama_helper.serve(complete, "fake-model", key=os.environ.pop(llama_helper.KEY_ENV, "")).serve_forever()
