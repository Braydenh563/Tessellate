"""Source text: the race needs two opens inside one PUT, which no natural path makes. Opening a document does not read it while a save of it is in flight (L-documents-2121).

The early read (`early`) was skipped only for a dirty editor; a save under way with the
flag already clear let the GET land before the PUT, so the old text showed and the next
save carried a stale hash (a false 409). Source check: the browser repro needs two
opens inside one PUT, which no natural path makes.
"""

from pathlib import Path

SRC = (Path(__file__).resolve().parents[1] / "frontend" / "js" / "documents-surface.js").read_text(encoding="utf-8")


def test_early_read_skips_a_save_in_flight():
    assert "const early = docDirty || docSaveQueue.inFlight ? null : get();" in SRC


def test_open_waits_for_the_save_before_fetching():
    save = SRC.index("if (docDirty) await saveDocument(")
    wait = SRC.index("if (docSaveQueue.inFlight) await docSaveQueue.inFlight;")
    assert save < wait < SRC.index("const doc = await (early || get());")
