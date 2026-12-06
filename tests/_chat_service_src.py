"""The chat turn's source text for tests that assert on it.

`chat_service.py` was split into sibling modules (`chat_service_*.py`, each a
layer of the turn) to stay under its size line; a test that asserts a snippet
of the turn is in "the chat service" reads the whole group here.
"""

from __future__ import annotations

from pathlib import Path

API = Path(__file__).resolve().parents[1] / "src" / "tessellate" / "api"


def chat_service_text() -> str:
    """The resident module first, then each sibling layer in file-name order."""
    names = ["chat_service.py", *sorted(p.name for p in API.glob("chat_service_*.py"))]
    return "\n".join((API / n).read_text(encoding="utf-8") for n in names)
