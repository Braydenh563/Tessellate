"""The same vault imported from two windows at once is one set of notes: the second waits for the first."""

from __future__ import annotations

import threading
import time

from tessellate.core.database import Entry
from tessellate.entry import app_import


def test_two_imports_at_once_make_no_twins(client, session, monkeypatch):
    real = app_import._already_here

    def slow(*args):
        found = real(*args)
        time.sleep(0.4)  # long enough that the other has asked too, unless it is made to wait
        return found

    monkeypatch.setattr(app_import, "_already_here", slow)
    answers = []

    def run():
        files = [("files", ("v/Soil.md", b"Compost.\n", "application/octet-stream"))]
        answers.append(client.post("/import/app?source=obsidian", files=files).json())

    threads = [threading.Thread(target=run) for _ in range(2)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(60)
    assert sorted(a.get("imported") for a in answers) == [0, 1]
    assert session.query(Entry).filter(Entry.source_path.isnot(None)).count() == 1
