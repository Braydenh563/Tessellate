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
import threading
from collections.abc import Callable, Iterator
from contextlib import contextmanager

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
#: **How long the others keep it while a frame is made** (L-general-12902). A picture of the desktop companion gives the
#: interpreter up some 40 to 60 times (Pillow and Windows do at each call), so beside one busy thread a picture of 4 ms
#: took 72, beside four of them 263; with this 12 and 57 (9 and 42 with fewer calls). On Windows a wait of 1 ms ends on a 15.6 ms clock tick, and one
#: this short is no wait: the threads that want the interpreter spin for it, which is right for a few ms a frame and
#: wrong for longer. The work beside it is as fast with one thread busy, a fifth slower with four, while a figure moves.
PROMPT_SECONDS = 0.00001
_prompt_lock = threading.Lock()
_prompt_held = 0
_prompt_before = SWITCH_SECONDS


def begin() -> None:
    gc.set_threshold(*THRESHOLDS)
    sys.setswitchinterval(SWITCH_SECONDS)


@contextmanager
def prompt() -> Iterator[None]:
    """For the thread that owes the screen a frame, around its work and never around a wait. The setting is the whole
    process's, so the first of several to ask keeps what was there and the last to finish puts it back."""
    global _prompt_held, _prompt_before
    with _prompt_lock:
        if not _prompt_held:
            _prompt_before = sys.getswitchinterval()
            sys.setswitchinterval(PROMPT_SECONDS)
        _prompt_held += 1
    try:
        yield
    finally:
        with _prompt_lock:
            _prompt_held -= 1
            if not _prompt_held:
                sys.setswitchinterval(_prompt_before)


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
