"""The fingerprint of a model when it was downloaded (L-general-647).

Recommended chat and OCR models come from third-party Hub repos by tag, so the weights are whatever
the repo held on the day. The app cannot ship a digest for a tag that moves, so it keeps trust on
first use: the digest the runner reported right after a download is written beside the data, and a
later listing that reports a different one is flagged ("changed since you downloaded it"). A name the
app did not download has no record and is never flagged.
"""

from __future__ import annotations

import json
import logging
import threading
from pathlib import Path

from tessellate.core.atomic_io import atomic_write_json

_FILE = "model_digests.json"
_lock = threading.Lock()


def _path() -> Path:
    from tessellate.core import deps

    return deps.get_config().data_dir / _FILE


def _read(path: Path) -> dict[str, str]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return {k: v for k, v in data.items() if isinstance(k, str) and isinstance(v, str)} if isinstance(data, dict) else {}


def _same_name(a: str, b: str) -> bool:
    def norm(n: str) -> str:
        return n if ":" in n else f"{n}:latest"

    return norm(a) == norm(b)


def remember(name: str, models: list[dict], path: Path | None = None) -> bool:
    """Keep the digest of the listed model `name` stands for; False when it is not listed or has none."""
    hit = next((m for m in models if _same_name(str(m.get("name", "")), name) and m.get("digest")), None)
    if hit is None:
        return False
    target = path or _path()
    with _lock:
        known = _read(target)
        known[str(hit["name"])] = str(hit["digest"])
        atomic_write_json(target, known)
    return True


def remember_after_pull(client, name: str) -> None:  # noqa: ANN001
    """The hook of a finished download: never lets a failure here turn it into an error."""
    try:
        remember(name, client.list_models())
    except Exception:  # noqa: BLE001
        logging.getLogger("tessellate.models").info("could not record the digest of %s", name, exc_info=True)


def annotate(models: list[dict], path: Path | None = None) -> list[dict]:
    """The listing with `digest_changed: true` on a model whose digest is not the one recorded at download."""
    try:
        known = _read(path or _path())
    except Exception:  # noqa: BLE001  # no app state: a script or a test
        return models
    if not known:
        return models
    out = []
    for m in models:
        before = known.get(str(m.get("name", "")))
        out.append({**m, "digest_changed": True} if before and m.get("digest") and m["digest"] != before else m)
    return out
