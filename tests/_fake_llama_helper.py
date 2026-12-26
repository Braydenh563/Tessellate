"""A stand-in for `ai/llama_helper.py` in tests (L-chat-873): the real helper's
HTTP dialect (`llama_helper.serve`) with a canned engine instead of llama.cpp.

    python scratchpad/fake_llama_helper.py --port N [--exit-now]

Prints its port first, like the helper; `--exit-now` exits before that, a
helper that crashes on start.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from tessellate.ai import llama_helper  # noqa: E402


def complete(arguments: dict, stream: bool):  # noqa: ANN201
    last = str(arguments["messages"][-1].get("content") or "")
    text = f"echo: {last}"
    if stream:
        return iter([{"choices": [{"index": 0, "delta": {"content": part}}]} for part in (text[:4], text[4:])])
    return {"choices": [{"index": 0, "message": {"role": "assistant", "content": text}, "finish_reason": "stop"}]}


if __name__ == "__main__":
    if "--exit-now" in sys.argv:
        raise SystemExit(3)
    port = int(sys.argv[sys.argv.index("--port") + 1]) if "--port" in sys.argv else 0
    llama_helper.serve(complete, "fake-model", port).serve_forever()
