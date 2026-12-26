"""One computed result per name, for the notebook as it is now: the graph's routes and the topics the chat reads share it."""

from __future__ import annotations

import threading

from sqlalchemy.orm import Session

from tessellate.core import deps, text_memo
from tessellate.core.database import Entry, writes
from tessellate.core.read_scope import scope
from tessellate.repo import graph_layers
from tessellate.repo import relations as relations_repo

# --- caching the two expensive derivations (ROADMAP §40, items 4 and 5) ----------
#
# Similarity edges are an all-pairs vector comparison and PageRank is fifteen
# passes over every node and edge. Both were recomputed from scratch on every
# request, which made `/graph` the most expensive endpoint in the app and made
# `/graph/local`, "focus mode", which is supposed to be the *cheap* one, pay
# the full notebook cost to draw a neighbourhood.
#
# Neither can be made local. Centrality is a global property by definition, and
# a similarity edge can join two notes at opposite ends of the notebook, so
# restricting either to the visited set would return different, wrong numbers.
# What they can be is computed once per version of the notebook.
#
# The version is a fingerprint of cheap aggregates rather than a counter
# someone has to remember to bump, a counter is a thing to forget, and a
# forgotten one serves a stale graph indefinitely. `updated_at` moves on any
# note edit, and the two counts move on anything created or destroyed.
#
# A link removed and another added between two requests leaves the count
# identical, so the newest link's time is in it too (GRAPH_PLAN 518 (3)): any
# add moves it, any removal moves the count. Not the newest id: SQLite hands
# a deleted top id to the next row, so remove-then-add kept it (measured).
lock = threading.Lock()
slots: dict[str, tuple] = {}
_building: dict[str, threading.Lock] = {}


def fingerprint(session: Session) -> tuple:
    return (
        # Which notebook. The cache is process-global while the counts below
        # are emphatically not unique, two notebooks holding three notes each
        # collide trivially, and so do two tests. Without this, restoring a
        # backup or pointing TESSELLATE_DATA_DIR somewhere else could be served
        # the previous notebook's centrality.
        # And which space. Every count below is already narrowed to it (the
        # session's workspace filter), but two spaces with equal counts and
        # an equal newest edit would otherwise share one centrality. First,
        # because `remarks_warm` reads it back to build for the same space.
        scope(session),
        *graph_layers.live_count_and_newest(session),
        # Two note writes in one clock tick share a newest edit.
        writes(Entry),
        relations_repo.count(session),
        relations_repo.newest(session),
    )


def cached(name: str, fingerprint: tuple, build):  # noqa: ANN001
    """`build()`'s result for this version of the notebook, computed once.

    One slot per name, not an LRU: only the current version is ever asked for,
    and keeping the previous one alive holds a whole graph's worth of floats
    for nobody.
    """
    with lock:
        hit = slots.get(name)
        if hit is not None and hit[0] == fingerprint:
            return hit[1]
        building = _building.setdefault(name, threading.Lock())
    #: L-world-class-626: one build per name at a time. Eight clients asking
    #: while notes changed each ran community detection on the same version;
    #: the ones behind the first now wait and read its result.
    with building:
        with lock:
            hit = slots.get(name)
            if hit is not None and hit[0] == fingerprint:
                return hit[1]
        value = build()
        with lock:
            slots[name] = (fingerprint, value)
    return value


def clear() -> None:
    """Forget every slot."""
    with lock:
        slots.clear()


deps.register_cache_reset(clear)
text_memo.register(clear)
