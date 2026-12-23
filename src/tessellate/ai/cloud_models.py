"""The models Ollama runs on its own servers, refused while the AI is kept on this machine (L-general-3821).

Ollama answers on 127.0.0.1 for these too and passes the prompt on, so the address check
(`security.check_backend_url`) says "local" while the notes in it leave the computer. Such a model is named
`-cloud` or `:cloud`; one copied under another name keeps only `remote_host`, in `/api/show` and `/api/tags`.
Both clients ask `refuse` before every request that carries a prompt.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from urllib.parse import urlsplit

import requests

from tessellate.ai.provider import ProviderError
from tessellate.core import deps

#: Ollama's own port: a server there is one without asking. On any other port a `/v1` address may be Ollama too
#: (`OLLAMA_HOST`, a tunnel, a container), and its models are the same as at its `/api` one.
_OLLAMA_PORT = 11434
#: root address -> whether it is an Ollama, once it has answered (L-general-3840).
_ollama: dict[str, bool] = {}
#: Connect, then read: it is on this machine or this network, and a chat waits on it.
_ASK_SECONDS = (2, 3)
_NAMED = re.compile(r"[-:]cloud$", re.IGNORECASE)
#: (server, model) seen with a `remote_host`: known when `/api/show` later does not answer.
_seen: set[tuple[str, str]] = set()
#: How to ask an Ollama reached through its `/v1` address: `ollama_client` puts its own class here, and the
#: clients made are kept, for the answers they remember.
make_client: Callable[[str], object] | None = None
_clients: dict[str, object] = {}

_REFUSED = (
    "“{model}” runs on Ollama's servers, not on this computer, and Tessellate is set to keep the AI local, so "
    "nothing is sent to it. Pick another model in Settings, Models, or turn off “Keep the AI on this machine” there."
)
_ALLOWED = "“{model}” runs on Ollama's servers. Your notes and questions are sent to it over the internet."


def _bare(model: str) -> str:
    return model.strip().lower().removesuffix(":latest")


def _server(base_url: str) -> str:
    return urlsplit(base_url).netloc


def is_cloud(row: object) -> bool:
    """Whether a row of the model list is one of them."""
    return isinstance(row, dict) and (bool(row.get("remote_host")) or _NAMED.search(str(row.get("name") or "").strip()) is not None)


def learn(base_url: str, rows: object) -> None:
    """Remember the ones a model list names."""
    if isinstance(rows, list):
        _seen.update((_server(base_url), _bare(str(row.get("name") or ""))) for row in rows if is_cloud(row))


def warning(base_url: str, model: str, local_only: bool) -> tuple[str, bool] | None:
    """What the model's status says about it, and whether prompts stay here, or None for a model of this
    machine. Read from the name and what the model list said, so a status poll costs no request."""
    if not (_NAMED.search(model.strip()) or (_server(base_url), _bare(model)) in _seen):
        return None
    return ((_REFUSED if local_only else _ALLOWED).format(model=model), local_only)


def forget() -> None:
    _seen.clear()
    _ollama.clear()
    _clients.clear()


def _is_ollama(root: str) -> bool:
    """Whether the server at `root` is an Ollama, asked once: only Ollama's `/api/version` holds a version, and other
    servers of the `/v1` dialect answer 404 or an error body there. No answer at all is not remembered."""
    if urlsplit(root).port == _OLLAMA_PORT:
        return True
    if root not in _ollama:
        try:
            said = requests.get(f"{root}/api/version", timeout=_ASK_SECONDS, allow_redirects=False)
            body = said.json() if said.ok else {}
        except requests.JSONDecodeError:
            body = {}
        except requests.RequestException:
            return False
        _ollama[root] = isinstance(body, dict) and bool(body.get("version"))
    return _ollama[root]


def runs_elsewhere(base_url: str, model: str, show: Callable[[str], dict] | None = None) -> bool:
    """Whether `model` at `base_url` is one of them. Silence from the server reads as no: an older Ollama
    has none, and a slow answer must not stop a model that is on this machine."""
    if _NAMED.search(model.strip()):
        return True
    if show is None:
        root = base_url.rstrip("/").removesuffix("/v1")
        if make_client is None or not _is_ollama(root):
            return False
        show = _clients.setdefault(root, make_client(root)).show
    known = (_server(base_url), _bare(model))
    if known not in _seen and show(model).get("remote_host"):
        _seen.add(known)
    return known in _seen


def refuse(base_url: str, model: str, show: Callable[[str], dict] | None = None) -> None:
    """Raise, before anything is sent, when `model` is one of them and the AI is kept on this machine."""
    config = deps.peek_config()
    if (config is None or config.get_preference("local_only_ai", True)) and runs_elsewhere(base_url, model, show):
        raise ProviderError(_REFUSED.format(model=model))

