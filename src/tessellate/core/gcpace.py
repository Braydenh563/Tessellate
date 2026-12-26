"""How often Python looks for unreachable cycles, set for an app that starts by building a great deal it keeps.

Every 700 new objects start a collection, and the deep ones walk everything alive. Building the routes and the word
tables makes several hundred thousand objects that all stay, so a start spent 0.9 s of its 3.9 s looking through them
(1,387 collections, none finding much), and each first read of the notes walked them again (L-general-5706). So the
app collects less often (`begin`, in the launcher before the app is imported), and once the routes are in, what is alive then is set aside
from every later collection (`settle`): those objects live as long as the process.
"""

from __future__ import annotations

import gc

#: Young objects between two looks; a middle look every 20 of those, a deep one every 20 of these.
THRESHOLDS = (20_000, 20, 20)


def begin() -> None:
    gc.set_threshold(*THRESHOLDS)


def settle() -> None:
    """Only in a process `begin` paced: a test session builds many apps and keeps none."""
    if gc.get_threshold() == THRESHOLDS:
        gc.freeze()
