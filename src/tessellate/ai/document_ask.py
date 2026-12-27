"""The AI panel's Ask mode: a question answered from one document (L-documents-300).

The same provider path as `/ai-edit` (the documents feature's model through
`deps.get_ollama()`, one non-streamed chat turn) and `code_assist`'s prompt
budget. Nothing here can change the document: the prompt forbids an edit and
the route has no write to the text.
"""

from __future__ import annotations

from tessellate.ai import offline, presets
from tessellate.ai.code_assist import MAX_CODE_CHARS
from tessellate.ai.model_manager import ModelManager
from tessellate.ai.ollama_client import OllamaError
from tessellate.ai.provider import Provider

SYSTEM = (
    "You answer questions about one document. Answer only from the document below. "
    "If the document does not say, reply that the document does not say, and do not guess. "
    "Never rewrite, edit or return a changed version of the document; answer in short plain sentences."
)
#: The last exchanges sent back so a follow-up ("and then?") has its subject, each cut short: a small model's window.
FOLLOW_UPS = 3
FOLLOW_UP_CHARS = 1200
OFFLINE = "The AI isn't running, so it can't answer this yet. Nothing you've typed is lost."


def build_messages(content: str, question: str, earlier: list[tuple[str, str]]) -> list[dict]:
    parts = [f"DOCUMENT:\n{content[:MAX_CODE_CHARS]}"]
    if earlier:
        talk = "\n\n".join(f"Q: {q[:FOLLOW_UP_CHARS]}\nA: {a[:FOLLOW_UP_CHARS]}" for q, a in earlier[-FOLLOW_UPS:])
        parts.append(f"EARLIER IN THIS THREAD:\n{talk}")
    parts.append(f"QUESTION: {question.strip()}")
    return [{"role": "system", "content": SYSTEM}, {"role": "user", "content": "\n\n".join(parts)}]


def answer(content: str, question: str, earlier: list[tuple[str, str]], models: ModelManager, backend: Provider) -> str | None:
    """The answer text, or None when no model answers (the caller says so and stores nothing)."""
    if not backend.is_running():
        return None
    try:
        reply = backend.chat(models.chat_model(), build_messages(content, question, earlier), mode=presets.BACKGROUND_MODE)
    except OllamaError:
        return None
    return (reply.get("content") or "").strip() or None


def offline_message() -> str:
    return offline.offline_message(OFFLINE)
