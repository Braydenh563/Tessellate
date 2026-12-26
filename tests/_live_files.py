"""Under `-n`, a module whose module-scoped fixture starts processes stays on one worker (L-general-7502).

Handed out test by test, each worker that drew one built the fixture again: a server and its browsers per worker.
Everything else is still shared test by test. A custom scheduler rather than `xdist_group` marks, which rename tests.
"""

from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path

from xdist.scheduler import LoadScopeScheduling

#: A fixture kept for the module, in a file that starts something.
_KEPT = re.compile(r"scope=[\"']module[\"']")
_STARTS = re.compile(r"\bsubprocess\.|\bbrowser_run\b|_live_server")


@lru_cache(maxsize=None)
def _held_by_one(path: Path) -> bool:
    try:
        source = path.read_text(encoding="utf-8")
    except OSError:
        return False
    return bool(_KEPT.search(source) and _STARTS.search(source))


def scope_of(root: Path, nodeid: str) -> str:
    """The unit of work a test belongs to: its file when the file must stay together, else itself."""
    name = nodeid.split("::", 1)[0]
    return name if _held_by_one(root / name) else nodeid


class LiveFilesTogether(LoadScopeScheduling):
    def _split_scope(self, nodeid: str) -> str:
        return scope_of(self.config.rootpath, nodeid)
