"""One copy of a text that many test modules keep.

Some 800 test modules read the app's scripts or sheets into a constant when they are imported, and every pytest-xdist
worker imports all of them: 1,779 MB of the same few texts per worker, 2.7 GB with the rest, before the first test
(measured 2026-12-23). Four workers and the growth of a run then filled a 16 GB CI runner, which died part way ("The
hosted runner lost communication with the server"). A text equal to one already kept is replaced by that one: strings
do not change, so a test sees no difference.
"""

from __future__ import annotations

from types import ModuleType

#: Shorter texts are not worth a look: all of them together are a few MB.
_WORTH = 20_000
_kept: dict[str | bytes, str | bytes] = {}


def _one(value):
    if isinstance(value, (str, bytes)):
        return _kept.setdefault(value, value) if type(value) in (str, bytes) and len(value) > _WORTH else value
    if type(value) is dict:
        for key, held in value.items():
            if type(held) in (str, bytes):
                value[key] = _one(held)
    elif type(value) is list:
        for at, held in enumerate(value):
            if type(held) in (str, bytes):
                value[at] = _one(held)
    return value


def share(module: ModuleType) -> None:
    """Give the module the kept copy of every long text it holds, on its own or in a list or a dict."""
    names = vars(module)
    for name, value in list(names.items()):
        if type(value) in (str, bytes, dict, list) and not name.startswith("__"):
            kept = _one(value)
            if kept is not value:
                names[name] = kept
