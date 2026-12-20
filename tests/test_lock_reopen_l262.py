"""Source text: the lock watcher is a MutationObserver on the overlay inside a
page-only closure, so the guards are read from the file; the blank editor and
its absence (text back, caret back) were measured in the running page."""
import pathlib

SRC = (pathlib.Path(__file__).resolve().parents[1] / "frontend/js/documents-cm-load.js").read_text()


def test_purge_runs_once_per_lock():
    assert "if (docWatchLock.locked) return;" in SRC
    assert "docWatchLock.locked = true;" in SRC
    assert "docWatchLock.locked = false" in SRC


def test_caret_written_down_before_purge():
    body = SRC[SRC.index("window.docRememberPositionNow?.()"):]
    assert body.index("docRememberPositionNow") < body.index("currentDoc = null")
