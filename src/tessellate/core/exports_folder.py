"""The exports folder: where a generated file goes, never over one already there.
"""

from __future__ import annotations

import os
import re
from pathlib import Path

from fastapi import HTTPException

from tessellate.core import clock, deps, diskspace
from tessellate.core.contained_file import _within


#: Where generated files land by default. Beside the notes rather than in the
#: OS Downloads folder, so "where your data is" stays one answer unless the
#: user deliberately points it elsewhere, see `_exports_dir` below, added
#: after a direct request for a configurable location ("I have to dig in the
#: app data files to find and access them").
EXPORTS_DIRNAME = "exports"


#: A generated export is text or a small archive, never a media library.
MAX_SAVE_BYTES = 50 * 1024 * 1024


def _exports_dir() -> Path:
    """`export_save_dir` preference if set (validated at save time, see
    `_validated_export_dir` in routes_settings.py: so this is always a real,
    writable directory when non-empty), else the default beside the notes.
    """
    custom = deps.get_config().get_preference("export_save_dir", "")
    return Path(custom) if custom else deps.get_config().data_dir / EXPORTS_DIRNAME


def export_target(filename: str) -> Path:
    """Where an export of this name goes: the exports folder (made if need be), never over a file already there."""
    exports = _exports_dir()
    exports.mkdir(parents=True, exist_ok=True)
    target = _within(exports, export_filename(filename), typed=True)
    # Never silently overwrite: two exports of the same chat on the same day
    # are two files someone may want to compare.
    if target.exists():
        stem, suffix = target.stem, target.suffix
        stamp = clock.wall().strftime("%Y%m%d-%H%M%S")
        target = _within(exports, f"{stem}-{stamp}{suffix}", typed=True)
    return target


def write_export(filename: str, data: bytes) -> dict:
    """Write a generated file next to the notes and say where it went."""
    if len(data) > MAX_SAVE_BYTES:
        raise HTTPException(status_code=413, detail="That file is too large to save.")

    target = export_target(filename)
    #: A half-written export is worse than no export: it lands in the folder
    #: Settings lists, under the name the person chose, and opens as a
    #: truncated file rather than as an obvious failure. `write_bytes`
    #: truncates first and fills after, so out of space leaves exactly that.
    with diskspace.partial_write(target):
        target.write_bytes(data)
    return {"path": str(target), "filename": target.name, "bytes": len(data)}


def export_filename(name: str) -> str:
    """A filename that cannot escape the exports folder.

    Not a sanitiser that tries to be clever, a whitelist. The name arrives
    from the browser, and the browser is not the trust boundary here even
    though the app is single-user: the AI writes some of these names.
    """
    cleaned = os.path.basename(str(name))  # drops any directory part, "..", drive letters
    cleaned = re.sub(r"[^A-Za-z0-9._ -]", "_", cleaned).strip(". ")
    if not cleaned:
        raise HTTPException(status_code=422, detail="That filename can't be used.")
    return cleaned[:120]
