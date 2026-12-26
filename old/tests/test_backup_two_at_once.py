"""Two backups asked for at the same moment (a double click, a second tab, the daily one) both succeed.

They chose the same name and wrote the same .partial files: of 20 paired requests 14 failed (audit c2).
"""

import threading

from tessellate.core import backup


def test_backups_started_together_each_make_a_whole_copy(client):
    client.post("/entries", json={"content": "keep me"})
    codes: list[int] = []
    for _ in range(4):
        gate = threading.Barrier(3)

        def press():
            gate.wait()
            made = client.post("/backups")
            codes.append(made.status_code)

        threads = [threading.Thread(target=press) for _ in range(3)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
    assert codes == [201] * 12


def test_the_second_waits_for_the_first(tmp_path, monkeypatch):
    running, seen = [], []
    real = backup.snapshot

    def slow(source, destination):
        running.append(destination)
        seen.append(len(running))
        threading.Event().wait(0.2)
        real(source, destination)
        running.pop()

    monkeypatch.setattr(backup, "snapshot", slow)
    database = tmp_path / "notes.db"
    import sqlite3

    with sqlite3.connect(database) as connection:
        connection.execute("CREATE TABLE t (x)")
    made: list = []
    threads = [threading.Thread(target=lambda: made.append(backup.backup_now(database, tmp_path))) for _ in range(2)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert seen == [1, 1] and len({path.name for path in made}) == 2 and all(path.exists() for path in made)
