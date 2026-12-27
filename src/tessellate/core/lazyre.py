"""A regular expression compiled on first use, not at import.

The composer's import budget is 0.2 s cold (tests/test_engine_budgets.py), and
`ai/recognise.py` alone spent about 20 ms of it compiling 64 patterns that a
given question mostly never reaches. A `LazyPattern` answers everything a
compiled pattern does (`search`, `sub`, `finditer`, `pattern`, `flags`) and
compiles once, on the first call that needs the engine.

It is not a `re.Pattern`: pass it to its own methods (`P.sub(...)`), never as
the first argument of `re.sub(P, ...)`, and compare a match's `.re` with
`P.compiled()`, never with `P` itself.
"""

from __future__ import annotations

import re
import threading
from collections.abc import Callable

_lock = threading.Lock()
#: Every pattern made and not compiled yet, for `compile_ahead`.
_waiting: list[LazyPattern] = []


class LazyPattern:
    __slots__ = ("pattern", "flags", "_compiled")

    def __init__(self, pattern: str, flags: int = 0) -> None:
        self.pattern = pattern
        self.flags = flags
        self._compiled: re.Pattern[str] | None = None
        _waiting.append(self)

    def compiled(self) -> re.Pattern[str]:
        if self._compiled is None:
            with _lock:
                if self._compiled is None:
                    self._compiled = re.compile(self.pattern, self.flags)
        return self._compiled

    def __getattr__(self, name: str):
        return getattr(self.compiled(), name)

    def __repr__(self) -> str:
        return f"LazyPattern({self.pattern!r})"


def compile_ahead(rest: Callable[[], None]) -> None:
    """Compile what no question has reached yet, `rest` between two: 2,000 patterns take about half a second, which the
    first question paid (L-chat-8503)."""
    while _waiting:
        _waiting.pop().compiled()
        rest()


def lazy_compile(pattern: str, flags: int = 0) -> LazyPattern:
    return LazyPattern(pattern, flags)


#: What `kept_rx` has made, one per row of the app's tables.
_kept: dict[tuple[str, int], re.Pattern] = {}


def kept_rx(pattern: str, flags: int = 0) -> re.Pattern:
    """A pattern out of one of the app's own tables, compiled once. `re.search(row, text)` leans on Python's cache, which
    holds 512 for the whole app: past that every question compiled hundreds of them again. Never for a pattern built from
    a person's words, which nothing here would forget when a note is sealed."""
    made = _kept.get((pattern, flags))
    if made is None:
        made = _kept[pattern, flags] = re.compile(pattern, flags)
    return made


def outside(pattern, said, text: str) -> str:
    """`text` with `said` run over everything `pattern` does not match; its matches kept as written."""
    out: list[str] = []
    last = 0
    for match in pattern.finditer(text):
        out.append(said(text[last : match.start()]))
        out.append(match.group(0))
        last = match.end()
    out.append(said(text[last:]))
    return "".join(out)
