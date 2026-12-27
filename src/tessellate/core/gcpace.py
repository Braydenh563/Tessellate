"""How often Python looks for unreachable cycles and changes threads, set for an app that starts by building a great deal it keeps.

Every 700 new objects start a collection, and the deep ones walk everything alive. Building the routes and the word
tables makes several hundred thousand objects that all stay, so a start spent 0.9 s of its 3.9 s looking through them
(1,387 collections, none finding much), and each first read of the notes walked them again (L-general-5706). So the
app collects less often (`begin`, in the launcher before the app is imported), and once the routes are in, what is alive then is set aside
from every later collection (`settle`): those objects live as long as the process.
"""

from __future__ import annotations

import gc
import sys
from collections.abc import Callable

#: Young objects between two looks; a middle look every 20 of those, a deep one every 20 of these.
THRESHOLDS = (20_000, 20, 20)


#: **How long one thread keeps the interpreter while another waits for it** (L-general-12900). A file of the page takes
#: the interpreter back about sixteen times (the socket, the disk, a thread's hand-over), and each time it waited this
#: long for every thread at work: beside four of them a file that takes 1 ms took 375 at Python's 5 ms, 86 at 1 ms. The
#: work itself is 6 % slower while others wait and no slower alone. Not under 1 ms: Windows waits in whole milliseconds,
#: and there a shorter one is none at all, so the waiting threads would spin.
SWITCH_SECONDS = 0.001
#: How long the start keeps Windows' clock at 1 ms. At its usual 15.6 a thread's 1 ms wait for the interpreter ends on
#: the next tick. The finer one costs power (before Windows 10 2004, the whole machine's), so it is for the start's work only.
TICK_HELD_SECONDS = 180.0


def begin() -> None:
    gc.set_threshold(*THRESHOLDS)
    sys.setswitchinterval(SWITCH_SECONDS)


def fine_clock(later: Callable[[float, Callable[[], object]], object]) -> None:
    """Windows' clock at 1 ms for the start; `later(seconds, fn)` gives it back. Only in a process `begin` paced."""
    if sys.platform != "win32" or gc.get_threshold() != THRESHOLDS:
        return
    import ctypes

    winmm = ctypes.WinDLL("winmm")
    if winmm.timeBeginPeriod(1) == 0:
        later(TICK_HELD_SECONDS, lambda: winmm.timeEndPeriod(1))


def settle() -> None:
    """Only in a process `begin` paced: a test session builds many apps and keeps none."""
    if gc.get_threshold() == THRESHOLDS:
        gc.freeze()
