"""The file work of removing an extra from a packaged build's own folder, with no pip and no state.

Split from `extras.py` (complexity ratchet, L-world-class-843): `_remove_from_frozen_target` there keeps the
steps and the outcome it reports; these two do the deleting, touching only files inside `root`.
"""

from __future__ import annotations

import shutil
from pathlib import Path


def unlink_dist_files(dist, root: Path, touched_dirs: set[Path]) -> list[str]:  # noqa: ANN001
    """Delete the files a distribution's RECORD lists that sit inside `root`, then its metadata folder.

    The folders emptied join `touched_dirs`; the paths that could not be deleted (Windows keeps open files)
    come back, relative to `root`."""
    stuck: list[str] = []
    for entry in dist.files or []:
        path = Path(str(dist.locate_file(entry))).resolve()
        if root not in path.parents or not path.is_file():
            continue
        try:
            path.unlink()
            touched_dirs.add(path.parent)
        except OSError:
            stuck.append(str(path.relative_to(root)))
    info_dir = getattr(dist, "_path", None)
    if info_dir is not None and root in Path(info_dir).resolve().parents:
        shutil.rmtree(info_dir, ignore_errors=True)
    return stuck


def prune_empty_dirs(touched_dirs: set[Path], root: Path) -> None:
    """A package's folder is left holding the `__pycache__` Python wrote after the install, which no RECORD
    lists. Deepest first, up to the root."""
    for folder in sorted(touched_dirs, key=lambda p: len(p.parts), reverse=True):
        while folder != root and root in folder.parents and folder.is_dir():
            leftovers = [child for child in folder.iterdir() if child.name != "__pycache__"]
            if leftovers:
                break
            shutil.rmtree(folder, ignore_errors=True)
            folder = folder.parent
