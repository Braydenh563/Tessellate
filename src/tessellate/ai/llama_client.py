"""The built-in model runner as a chat backend (L-chat-873).

`OpenAICompatClient` at the runner's loopback address. Choosing "Built-in" in
Settings, Models is the whole setup: no server to start, no address to type.

**Lazy.** Status polls and the model list never start the runner: they answer
from the two Packages rows (`llama_process.installed`). Only a request that
needs an answer (`_post`) starts it. The address is fixed for the app run
(`llama_process.port`), so the client never has to be rebuilt when the
runner restarts.
"""

from __future__ import annotations

from tessellate.ai import llama_process
from tessellate.ai.ollama_client import OllamaError
from tessellate.ai.openai_client import OpenAICompatClient


class BuiltinLlamaClient(OpenAICompatClient):
    def __init__(self, timeout: float = 600.0) -> None:
        super().__init__(base_url=llama_process.base_url(), timeout=timeout)

    def is_running(self) -> bool:
        """Ready to answer: both rows installed and the runner not given up on."""
        return llama_process.installed() and not llama_process.gave_up()

    def _fetch_catalog(self, refresh: bool = False) -> list[dict]:
        """The one pinned model, named from the Packages row; nothing to ask over the wire."""
        self._catalog_answered = llama_process.installed()
        if not self._catalog_answered:
            raise OllamaError(llama_process.NOT_INSTALLED_HINT)
        self._catalog = [{"id": llama_process.model_name(), "context_length": llama_process.CONTEXT}]
        return self._catalog

    def _fetch_props(self) -> dict:
        """No `/props` to ask: the window is the one the runner was started with."""
        return {"n_ctx": llama_process.CONTEXT}

    def _post(self, payload: dict, stream: bool):  # noqa: ANN202
        try:
            llama_process.ensure_started()
        except llama_process.HelperError as exc:
            raise OllamaError(str(exc)) from exc
        return super()._post(payload, stream)

    def embed(self, model: str, text: str) -> list[float]:
        raise OllamaError("The built-in model answers chat only; meaning search uses its own model.")
