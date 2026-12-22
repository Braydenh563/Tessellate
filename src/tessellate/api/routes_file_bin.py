"""The bin's pictures and files: look at one, delete one for good (L-general-4623).

They are listed with the rest of the bin (`routes_library._other_binned`) and
come back through the restore their Undo uses (`/media/restore` and
`/files/restore`, with the bin's token). The rules are `core/file_bin.py`'s.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from sqlalchemy.orm import Session

from tessellate.api.downloads import sealed_aware
from tessellate.core import deps, events, file_bin, undo_bin
from tessellate.core.deps import get_session

router = APIRouter(tags=["files"])
#: A plain `<img src>` carries no header: the cookie gate, under `/media`, the only paths the cookie is sent to.
media_router = APIRouter(tags=["files"])


def _held(session: Session, token: str) -> file_bin.Held:
    held = file_bin.one(session, deps.get_config().data_dir, token)
    if held is None:
        raise HTTPException(status_code=404, detail="That file is not in the bin.")
    return held


@media_router.get("/media/binned/{token}")
def binned_picture(token: str, session: Session = Depends(get_session)) -> Response:
    """A binned picture, for its card. Never another kind of file, and never a page: the
    response is sandboxed, so an SVG opened by its address runs nothing."""
    held = _held(session, token)
    if not (held.picture and (held.mime or "").startswith("image/") and held.path.is_file()):
        raise HTTPException(status_code=404, detail="There is no picture to show.")
    headers = {
        "Content-Security-Policy": "sandbox; default-src 'none'; style-src 'unsafe-inline'",
        "Cross-Origin-Resource-Policy": "same-origin",
        "X-Content-Type-Options": "nosniff",
    }
    return sealed_aware(held.path, media_type=held.mime, headers=headers)


@router.delete("/file-bin/{token}")
def purge_binned_file(token: str, session: Session = Depends(get_session)) -> dict:
    """Delete one binned picture or file for good."""
    held = _held(session, token)
    undo_bin.finish(deps.get_config().data_dir, held.token)
    events.record(session, "purged", "recycle_bin", None, "1 file")
    session.commit()
    return {"status": "ok"}
