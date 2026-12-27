"""A small disk of its own for the bad days, to fill up or turn read-only: a
tmpfs on Linux (root), a mounted virtual disk on Windows (an administrator).

    python scripts/small_disk.py mount FOLDER MEGABYTES
    python scripts/small_disk.py umount FOLDER
"""

from __future__ import annotations

import os
import subprocess
import sys
import time
from pathlib import Path


def _ran(*command: str) -> bool:
    return subprocess.run(command, capture_output=True, check=False).returncode == 0


def _diskpart(*lines: str) -> bool:
    script = Path(os.environ.get("TEMP", ".")) / "small-disk.txt"
    script.write_text("\n".join(lines) + "\n", encoding="ascii")
    done = subprocess.run(["diskpart", "/s", str(script)], capture_output=True, text=True, check=False)
    if done.returncode:
        print(f"diskpart {lines}: {done.returncode} {done.stdout[-400:]}", flush=True)
    return done.returncode == 0


def _image(place: Path) -> Path:
    return place.with_name(place.name + ".vhd")


def mount(place: Path, megabytes: int) -> bool:
    if os.name != "nt":
        return _ran("mount", "-t", "tmpfs", "-o", f"size={megabytes}m", "tmpfs", str(place))
    return _diskpart(f'create vdisk file="{_image(place)}" maximum={megabytes} type=fixed', "attach vdisk",
                     "create partition primary", "format fs=ntfs quick", f'assign mount="{place}"')


def umount(place: Path) -> None:
    if os.name != "nt":
        _ran("umount", "-l", str(place))
        return
    #: Windows can hold the image a moment after its last file closes: delete again, then leave it in Temp. A detach
    #: that has worked is not repeated (diskpart fails it as "already detached").
    detached = False
    for _ in range(20):
        detached = detached or _diskpart(f'select vdisk file="{_image(place)}"', "detach vdisk")
        try:
            _image(place).unlink(missing_ok=True)
            return
        except PermissionError:
            time.sleep(0.5)
    print(f"left behind, {'detached' if detached else 'still attached'}: {_image(place)}", flush=True)


def writable(place: Path, on: bool) -> bool:
    """Turn the disk read-only, or back. On Windows the volume itself refuses: a deny rule on the folder let a write through."""
    if os.name != "nt":
        return _ran("mount", "-o", f"remount,{'rw' if on else 'ro'}", str(place))
    #: By its mount folder: `select vdisk` selects no disk or volume for `attributes` to act on (run 52086815409).
    return _diskpart(f'select volume="{place}"', f"attributes volume {'clear' if on else 'set'} readonly")


if __name__ == "__main__":
    what, where = sys.argv[1], Path(sys.argv[2])
    if what == "mount":
        sys.exit(0 if mount(where, int(sys.argv[3])) else 1)
    umount(where)
