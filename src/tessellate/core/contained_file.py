"""One name joined to one folder, refused with a 422 when it reaches outside.
"""

from __future__ import annotations
from pathlib import Path
from fastapi import HTTPException
from tessellate.core import paths


def _within(base_dir: Path, name: str, *, typed: bool = False) -> Path:
    """`base_dir / name` through `paths.contained`, a 422 when it reaches
    outside. The one containment check for exports, uploads and media; the
    CodeQL history of its shape is in `core/paths.py`. `typed`: the name is
    one the person wrote (an export), so the sentence says filename."""
    try:
        return paths.contained(base_dir, name)
    except paths.OutsideFolder:
        if typed:
            raise HTTPException(status_code=422, detail="That filename can't be used.") from None
        raise HTTPException(status_code=422, detail="That file can't be used.") from None
