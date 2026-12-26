"""L-general-2034: how long a whole search takes as the notebook grows.

    PYTHONPATH=src .venv/bin/python scratchpad/search_scale_bench.py [paragraphs]

The corpus and the hashed embedder are `chunk_retrieval_bench`'s, so no model is
timed: what is measured is the scoring over every stored vector, the keyword
search and the fusing (`search_manager.retrieve`). A real embedder adds its own
time for the query, the same at any size. Prints the median and p95 for the
scoring alone and the whole search, the first search after a start, one after a
note is edited, and the memory the vectors take.
"""

from __future__ import annotations

import json
import random
import resource
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from chunk_retrieval_bench import HashEmbeddings, corpus  # noqa: E402
from sqlalchemy import text  # noqa: E402

from tessellate.core import deps  # noqa: E402
from tessellate.core.database import Entry  # noqa: E402
from tessellate.search import search_manager  # noqa: E402


def _memory() -> int:
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss // 1024


def _timed(ask, queries: list[str]) -> str:
    times = []
    for query in queries:
        started = time.perf_counter()
        ask(query)
        times.append((time.perf_counter() - started) * 1000)
    times.sort()
    return f"median {times[len(times) // 2]:.0f} ms, p95 {times[int(len(times) * 0.95)]:.0f} ms"


def run(paragraphs: int) -> None:
    deps.init_app_state(data_dir=Path(tempfile.mkdtemp(prefix="scalebench-")))
    service = HashEmbeddings()
    deps.override_ai(embeddings=service)
    session = deps.get_db().session()
    notes, asked = corpus(round(paragraphs / 3.33), random.Random(7))
    started = time.perf_counter()
    for at, content in enumerate(notes):
        entry = Entry(content=content, tags=json.dumps([]))
        session.add(entry)
        session.flush()
        service.store_for_entry(session, entry)
        if at % 2000 == 0:
            session.commit()
    session.commit()
    rows = session.execute(text("select count(*) from chunk_vectors")).scalar()
    before = _memory()
    print(f"{len(notes)} notes, {rows} paragraph vectors, stored in {time.perf_counter() - started:.0f} s", flush=True)
    queries = [query for _n, query in asked][:100]

    def whole(query: str) -> None:
        search_manager.retrieve(session, query, service)

    print("first search:", _timed(whole, queries[:1]), flush=True)
    print("whole search:", _timed(whole, queries[1:]), flush=True)
    print("scoring only:", _timed(lambda q: search_manager.semantic_search(session, q, service, limit=10), queries[1:]), flush=True)
    note = session.get(Entry, 1)
    note.content += " edited"
    session.commit()
    service.store_for_entry(session, note)
    session.commit()
    print("after an edit:", _timed(whole, queries[:1]), f"; memory added by searching {_memory() - before} MB", flush=True)
    session.close()


if __name__ == "__main__":
    run(int(sys.argv[1]) if len(sys.argv) > 1 else 10_000)
