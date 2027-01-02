"""Find room says what takes the space (L-general-10604): it opened one 21 KB backup, a 102 MB file in the folder was
named nowhere, and the full disk's notice said full while Settings said "Only 14.9 MB left"."""

from __future__ import annotations

from tessellate.core import deps, diskspace, space_used, spare_room


def _write(path, size):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"x" * size)


def _storage(client) -> dict:
    return client.get("/storage?fresh=true").json()


def test_a_big_file_in_the_folder_is_named(client):
    data = deps.get_config().data_dir
    before = _storage(client)
    _write(data / "holiday.mp4", 5_000_000)
    _write(data / "models" / "small.bin", 3_000_000)
    _write(data / "note.txt", 10)
    after = _storage(client)
    assert after["other_bytes"] - before["other_bytes"] >= 8_000_010
    names = [one["name"] for one in after["other"]]
    assert [n for n in names if n in ("holiday.mp4", "models")] == ["holiday.mp4", "models"] and "note.txt" not in names


def test_nothing_is_counted_twice(tmp_path):
    for name in ("uploads/a", "media/b", "backups/c", "undo-bin/d", "python-extras/e", "book.db", "book.db-wal"):
        _write(tmp_path / name, 2_000_000)
    diskspace._dir_sizes.clear()
    assert space_used.rest(tmp_path, tmp_path / "book.db") == (0, [])


def test_the_kept_room_is_called_what_it_is(tmp_path):
    _write(tmp_path / spare_room.NAME, 2_000_000)
    assert space_used.rest(tmp_path, tmp_path / "book.db") == (2_000_000, [{"name": "room kept for a full disk", "bytes": 2_000_000}])


def test_looking_again_after_clearing_some_shows_it(client):
    film = deps.get_config().data_dir / "films" / "holiday.mp4"
    _write(film, 5_000_000)
    before = _storage(client)["other_bytes"]
    film.unlink()
    assert client.get("/storage").json()["other_bytes"] == before  # the other callers keep the cached walk
    assert before - _storage(client)["other_bytes"] >= 5_000_000


def test_the_bin_has_its_own_number(client):
    _write(deps.get_config().data_dir / "undo-bin" / "gone.jpg", 4_000)
    assert _storage(client)["bin_bytes"] == 4_000


def test_settings_knows_the_disk_is_full(client, monkeypatch):
    assert _storage(client)["low_disk"] is None
    monkeypatch.setattr(spare_room, "left", lambda _dir: 15_000_000)
    assert _storage(client)["low_disk"] == 15_000_000


def test_another_device_is_not_told_the_names(client, monkeypatch):
    from tessellate.api import routes_backups

    _write(deps.get_config().data_dir / "holiday.mp4", 5_000_000)
    monkeypatch.setattr(routes_backups, "is_another_device", lambda _request: True)
    body = _storage(client)
    assert body["other"] == [] and body["other_bytes"] >= 5_000_000
