"""The set of frames loaded at app start (L-general-2324: reading and measuring them made the first minimise a cold start),
held until the first runner takes it. The lock is held while it loads, so a runner that comes early waits for it and
does not read the same files again."""

from __future__ import annotations

import logging
import threading
from pathlib import Path

from tessellate.core.overlay.sprites import SpriteSet

logger = logging.getLogger(__name__)

_preloaded: tuple[SpriteSet, int] | None = None
_preload_lock = threading.Lock()

def preload(look: str, dpi: int, directory: Path | None = None) -> None:
    """Load `look`'s pictures and measure them at `dpi` (any thread). A failure is logged and leaves nothing."""
    global _preloaded
    with _preload_lock:
        try:
            spr = SpriteSet(look, directory)
            if spr.missing():
                return
            for name in spr.available():
                spr._load(name)
            spr.metrics(dpi)
        except Exception:  # noqa: BLE001 - the runner loads them itself, and says what is wrong
            logger.warning("overlay: the frames could not be loaded ahead", exc_info=True)
            return
        _preloaded = (spr, int(dpi))


def adopt(look: str, directory: Path | None = None, dpi: int | None = None) -> SpriteSet | None:
    """The preloaded set when it is this look's, once; None otherwise. Measured at another dpi, its boxes are dropped:
    `metrics` would scale them, which is for a drag, and a first start measures."""
    global _preloaded
    with _preload_lock:
        if _preloaded is None:
            return None
        spr, at = _preloaded
        want = SpriteSet(look, directory)
        if (spr.look, spr.directory) != (want.look, want.directory):
            return None
        _preloaded = None
    if dpi is not None and int(dpi) != at:
        spr._metrics, spr._metrics_base = {}, None
    return spr
