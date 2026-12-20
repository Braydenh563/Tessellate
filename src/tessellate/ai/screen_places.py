"""Where the agent may take the person on screen (L-chat-990).

The agent drives the app through the app's own catalogue and nothing else:
the rows of Tools and features (`featureCatalog`, frontend/js/app-features.js)
that go to a tab or to one control (`tab`, `reveal`). A row that runs code
(`act`) is not a place, so the agent can move and point but never press.
The page lands on a place with `revealFeature`, the path a person's own click
on that row takes, so there is no selector or coordinate for a model to make
up: a name resolves to a row here, or the call is refused.

The table is read from the file the page itself loads, once, so the two
cannot drift (`tests/test_screen_places.py` holds the count).
"""

from __future__ import annotations

import difflib
import re
from dataclasses import dataclass
from functools import lru_cache

from tessellate.core.paths import bundle_root

#: One catalogue row that goes somewhere: its name, and the tab or reveal key.
#: Tools and features writes `name, desc`; the command palette writes `label` with its icon first.
_ROW = re.compile(
    r'\{\s*(?:name:\s*"((?:[^"\\]|\\.)*)",\s*desc:\s*"(?:[^"\\]|\\.)*"|label:\s*"ph:[\w-]+ ((?:[^"\\]|\\.)*)"),\s*(tab|reveal):\s*"([\w:-]{1,60})"'
)
#: Places in one call: a walk the person can follow and stop, not a film.
MAX_PLACES = 6
OUTCOMES = frozenset({"shown", "missing", "stopped"})


@dataclass(frozen=True)
class Place:
    name: str
    how: str  # "tab" or "reveal"
    key: str

    def step(self) -> dict:
        return {"name": self.name, self.how: self.key}


@lru_cache(maxsize=1)
def places() -> tuple[Place, ...]:
    try:
        source = (bundle_root() / "frontend" / "js" / "app-features.js").read_text(encoding="utf-8")
    except OSError:
        return ()
    seen: dict[str, Place] = {}
    for feature, command, how, key in _ROW.findall(source):
        name = feature or command
        seen.setdefault(name.casefold(), Place(name, how, key))
    return tuple(seen.values())


def _words(text: str) -> set[str]:
    return set(re.findall(r"[a-z0-9]+", text.casefold()))


def known(name: str) -> Place | None:
    """The place with exactly this name, or None: what the audit route accepts."""
    wanted = " ".join(str(name).split()).casefold()
    return next((p for p in places() if p.name.casefold() == wanted), None)


def resolve(said: str) -> Place:
    """The one place these words name. LookupError, with the closest names, when none or several do."""
    exact = known(said)
    if exact:
        return exact
    asked = _words(str(said))
    if asked:
        inside = sorted((p for p in places() if asked <= _words(p.name)), key=lambda p: len(p.name))
        if len(inside) == 1 or (inside and len(_words(inside[0].name)) == len(asked)):
            return inside[0]
    names = [p.name for p in places()]
    near = difflib.get_close_matches(" ".join(str(said).split()), names, n=4, cutoff=0.5) or [p.name for p in places() if asked & _words(p.name)][:4]
    raise LookupError(", ".join(near))
