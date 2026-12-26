"""The saved look's frames, decoded on a worker at app start (L-general-2324), so the first start of the
overlay does not read them cold. Each preloaded set is handed out once."""

from __future__ import annotations

import logging
from pathlib import Path

from tessellate.core.overlay import sprites

logger = logging.getLogger(__name__)

_PRELOADED: dict[Path, tuple[int, sprites.SpriteSet]] = {}


def _stamp(directory: Path) -> int:
    """The newest write among a set's frames: a companion drawn again is a different set."""
    return max((p.stat().st_mtime_ns for p in directory.glob("*.png")), default=0)


def preload(look: str) -> None:
    """Decode every frame of a look; a failure is left for the start itself to report."""
    try:
        spr = sprites.SpriteSet(look)
        stamp = _stamp(spr.directory)
        for name in spr.available():
            spr._load(name)
        _PRELOADED[spr.directory] = (stamp, spr)
    except Exception:  # noqa: BLE001 - the start reads them itself
        logger.debug("overlay: the frames could not be preloaded", exc_info=True)


def take(look: str, directory: Path | None = None) -> sprites.SpriteSet:
    """The preloaded set for these frames, if they are still the ones on disk; else a new one."""
    spr = sprites.SpriteSet(look, directory)
    stamp, loaded = _PRELOADED.pop(spr.directory, (None, None))
    return loaded if loaded is not None and stamp == _stamp(spr.directory) else spr
