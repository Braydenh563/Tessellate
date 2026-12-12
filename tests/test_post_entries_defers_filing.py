"""Source text: the frontend callers are read as text, the one place every POST /entries call site shows up.

A note save never waits on the model unless the person chose a category (L-general-515).

Measured with a 1.5 s stand-in for the filing model: POST /entries without `defer_filing`
answered in 1,514 ms, with it in 35 ms. The capture window (capture.js) sent no flag, so each
note it saved waited for the model; Continue thread (entry-card.js) sent none either, though
its parent's category already decides, so the server never asks the model there (20 ms).
"""

from __future__ import annotations

import re
import time
from pathlib import Path

from tessellate.entry import filing_background

JS = Path(__file__).resolve().parents[1] / "frontend" / "js"
CALL = re.compile(r'(?:apiJson|call)\(\s*"/entries",\s*(?:\{\s*method: "POST"|"POST")')


def test_every_post_entries_caller_defers_or_names_a_category():
    bad = []
    for path in sorted(JS.glob("*.js")):
        text = path.read_text(encoding="utf-8")
        for hit in CALL.finditer(text):
            window = text[hit.start() : hit.start() + 700]
            if "category" in window or "defer_filing" in window:
                continue
            #: A payload built above the call carries the flag in the same file.
            if "payload" in window and "defer_filing" in text:
                continue
            bad.append(f"{path.name}:{text.count(chr(10), 0, hit.start()) + 1}")
    assert not bad, bad


def test_a_deferred_save_does_not_wait_for_the_model(client, monkeypatch):
    def slow(*args, **kwargs):
        time.sleep(1.0)
        return ("Recipes", 80, "llm")

    monkeypatch.setattr(filing_background, "_file_entry_now", slow)
    started = time.perf_counter()
    assert client.post("/entries", json={"content": "a note", "defer_filing": True}).status_code == 201
    assert time.perf_counter() - started < 0.5
