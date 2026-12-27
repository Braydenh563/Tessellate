"""What else the notebook's folder holds, beside what `GET /storage` counts by kind (L-general-10604).

"Find room" led to a list of one 21 KB backup while a 102 MB file sat in the folder and nothing in the app named it.
Whatever is in the folder and is no kind of its own is summed here, with its biggest things by name.
"""

from __future__ import annotations

import os
from pathlib import Path

from tessellate.core import diskspace, spare_room

#: Counted as a kind of its own: the notebook file, its folders, and the optional features' own.
_COUNTED = frozenset({"uploads", "media", "backups", "undo-bin", "python-extras"})
#: Smaller than this is not where the room went.
WORTH_NAMING = 1024 * 1024
NAMED = 3
#: What a thing in the folder is, where its name does not say.
_WORDS = {spare_room.NAME: "room kept for a full disk", "cache": "search and page caches", "llama-server": "the model engine", "server.log": "logs"}


def rest(data_dir: str | os.PathLike[str], db_path: str | os.PathLike[str]) -> tuple[int, list[dict]]:
    """The bytes of everything else in the folder, and the biggest of it: `[{"name", "bytes"}]`."""
    own = Path(db_path).name
    held: dict[str, int] = {}
    try:
        with os.scandir(data_dir) as entries:
            for entry in entries:
                if entry.name in _COUNTED or entry.name.startswith(own):
                    continue
                size = _size(entry)
                name = _WORDS.get(entry.name, entry.name)
                held[name] = held.get(name, 0) + size
    except OSError:
        return 0, []
    big = sorted(((size, name) for name, size in held.items() if size >= WORTH_NAMING), reverse=True)[:NAMED]
    return sum(held.values()), [{"name": name, "bytes": size} for size, name in big]


def _size(entry: os.DirEntry) -> int:
    try:
        if entry.is_symlink():
            return 0
        return diskspace.dir_bytes(entry.path) if entry.is_dir(follow_symlinks=False) else entry.stat(follow_symlinks=False).st_size
    except OSError:  # gone since the folder was listed
        return 0
