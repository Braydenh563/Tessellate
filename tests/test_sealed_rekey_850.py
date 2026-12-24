"""L-general-850: a vault key rotation carries every sealed file onto the new key.

`/auth/rotate-vault-key` re-keyed the database columns only, so a private
note's or board's pictures and files, and a private space's recordings, stayed
sealed under the old key and stopped opening. What must hold: after a
rotation every kind of sealed file reads back plain under the new key; a
rotation cut off at any point leaves each file whole under one of the two
keys and the next unlock finishes it; a second rotation after an interrupted
one leaves nothing behind under either older key.
"""

from __future__ import annotations

import pytest

from tessellate.core import crypto, deps, sealed_files, sealed_rekey, spacelock, vault
from tests.test_private_board_media_789 import _board, _picture
from tests.test_private_note_media_784 import PICTURE, _privacy
from tests.test_private_space_files import WEBM, _attach, _h, _png, _space, _unlock

PASSWORD = "first-pass"
SECRET = b"the locker code is 4715 behind the boathouse"


class Crash(BaseException):
    """A process dying part way: nothing after it runs, no handler sees it."""


@pytest.fixture()
def keys():
    made = [crypto.new_dek() for _ in range(3)]
    yield made
    vault.close()


@pytest.fixture()
def folder(tmp_path, monkeypatch):
    """A data folder with three sealed files (one of several frames) and a plain one."""
    monkeypatch.setattr(sealed_files, "FRAME", 16)
    for name in ("uploads", "media", "recordings"):
        (tmp_path / name).mkdir()
    return tmp_path


def _plant(folder, key) -> dict:
    vault.set_key(key)
    files = {
        folder / "uploads" / "a.txt": b"attachment " + SECRET,
        folder / "media" / "p.png": PICTURE,
        folder / "recordings" / "r.webm": WEBM + SECRET * 3,
    }
    for path, data in files.items():
        sealed_files.append(path, data[:20], sealed=True)
        sealed_files.append(path, data[20:], sealed=True)
    (folder / "media" / "plain.png").write_bytes(b"plain picture")
    return files


def _opens_with(path, key) -> bool:
    vault.set_key(key)
    try:
        sealed_files.read(path)
    except sealed_files.SealedDamaged:
        return False
    return True


def _all_read(files: dict, key) -> None:
    vault.set_key(key)
    for path, data in files.items():
        assert sealed_files.is_sealed(path)
        assert sealed_files.read(path) == data


def test_a_rotation_moves_every_sealed_file_and_leaves_plain_ones(folder, keys):
    old, new, _ = keys
    files = _plant(folder, old)
    assert sealed_rekey.begin(folder, old, new)
    assert (folder / sealed_rekey.MARKER).exists()
    assert sealed_rekey.carry(folder, old, new) == 0
    _all_read(files, new)
    assert not any(_opens_with(p, old) for p in files)
    assert (folder / "media" / "plain.png").read_bytes() == b"plain picture"
    assert not (folder / sealed_rekey.MARKER).exists()
    assert not list(folder.rglob(sealed_files.TMP_GLOB))


def test_a_rotation_cut_off_mid_swap_leaves_each_file_whole_under_one_key(folder, keys, monkeypatch):
    old, new, _ = keys
    files = _plant(folder, old)
    real, swaps = sealed_rekey._swap, []

    def crash_on_second(tmp, path):
        if swaps:
            raise Crash
        swaps.append(path)
        real(tmp, path)

    monkeypatch.setattr(sealed_rekey, "_swap", crash_on_second)
    assert sealed_rekey.begin(folder, old, new)
    with pytest.raises(Crash):
        sealed_rekey.carry(folder, old, new)
    monkeypatch.setattr(sealed_rekey, "_swap", real)
    under = [(_opens_with(p, old), _opens_with(p, new)) for p in files]
    assert sorted(under) == [(False, True), (True, False), (True, False)]
    assert (folder / sealed_rekey.MARKER).exists()
    sealed_files.sweep_leftovers(folder)  # the next boot: the half-written copy goes
    assert not list(folder.rglob(sealed_files.TMP_GLOB))
    assert sealed_rekey.resume(folder, new)  # the next unlock finishes the move
    _all_read(files, new)
    assert not (folder / sealed_rekey.MARKER).exists()


def test_a_copy_that_does_not_check_out_never_replaces_the_file(folder, keys, monkeypatch):
    old, new, _ = keys
    files = _plant(folder, old)
    real = sealed_rekey._reseal_into
    monkeypatch.setattr(sealed_rekey, "_reseal_into", lambda *a: real(*a) and b"not the same")
    assert sealed_rekey.begin(folder, old, new)
    assert sealed_rekey.carry(folder, old, new) == len(files)
    _all_read(files, old)
    assert (folder / sealed_rekey.MARKER).exists()
    assert not list(folder.rglob(sealed_files.TMP_GLOB))


def test_a_rotation_that_never_committed_leaves_the_files_and_drops_its_marker(folder, keys):
    old, new, _ = keys
    files = _plant(folder, old)
    assert sealed_rekey.begin(folder, old, new)  # then the commit failed: `new` was never kept
    assert sealed_rekey.resume(folder, old)
    _all_read(files, old)
    assert not (folder / sealed_rekey.MARKER).exists()


def test_a_second_rotation_after_an_interrupted_one_finishes_the_first(folder, keys, monkeypatch):
    first, second, third = keys
    files = _plant(folder, first)
    assert sealed_rekey.begin(folder, first, second)
    monkeypatch.setattr(sealed_rekey, "_swap", lambda tmp, path: (_ for _ in ()).throw(Crash))
    with pytest.raises(Crash):
        sealed_rekey.carry(folder, first, second)
    monkeypatch.undo()
    monkeypatch.setattr(sealed_files, "FRAME", 16)
    assert sealed_rekey.begin(folder, second, third)
    assert sealed_rekey.carry(folder, second, third) == 0
    _all_read(files, third)
    assert not any(_opens_with(p, k) for p in files for k in (first, second))


def test_a_file_neither_key_opens_is_left_as_it_was(folder, keys):
    old, new, stranger = keys
    files = _plant(folder, old)
    lost = folder / "uploads" / "lost.txt"
    vault.set_key(stranger)
    sealed_files.write_new_sealed(lost, b"sealed under a vault a reset removed")
    before = lost.read_bytes()
    assert sealed_rekey.begin(folder, old, new)
    assert sealed_rekey.carry(folder, old, new) == 0
    assert lost.read_bytes() == before
    _all_read(files, new)


@pytest.fixture()
def signed_in(client):
    spacelock.close_all()
    token = client.post("/auth/setup", json={"password": PASSWORD}).json()["token"]
    client.headers.update({"X-Auth-Token": token})
    yield client
    spacelock.close_all()


def _recording(client, space) -> tuple[int, bytes]:
    made = client.post("/recordings", json={"title": "standup", "mime": "audio/webm"}, headers=_h(space))
    rid, audio = made.json()["id"], WEBM + SECRET
    for at, part in ((0, audio[:20]), (20, audio[20:])):
        got = client.post(f"/recordings/{rid}/chunk", files={"file": ("c", part, "audio/webm")}, data={"at": str(at)}, headers=_h(space))
        assert got.status_code == 200, got.text
    finished = client.post(f"/recordings/{rid}/finish", json={"duration_ms": 1000}, headers=_h(space))
    assert finished.status_code == 200, finished.text
    return rid, audio


def _private_note_files(client) -> dict:
    up = client.post("/media/upload", files={"file": ("shot.png", PICTURE, "image/png")}).json()
    entry = client.post("/entries", json={"content": f"lab ![shot]({up['url']})"}).json()
    _privacy(client, entry["id"], True)
    got = client.post(f"/entries/{entry['id']}/files", files={"file": ("lab.txt", b"Lab " + SECRET, "text/plain")})
    board_pic = client.post("/media/upload", files={"file": ("b.png", _png(), "image/png")}).json()
    board = _board(client)
    _picture(client, board, board_pic["url"].rsplit("/", 1)[1])
    _privacy(client, board, True)
    return {
        up["url"]: PICTURE,
        f"/files/{got.json()['attachments'][-1]['id']}": b"Lab " + SECRET,
        board_pic["url"]: _png(),
    }


def _space_files(client) -> tuple[str, dict]:
    space = _space(client)
    _unlock(client)
    _nid, aid = _attach(client, space)
    lib = client.post("/media/upload", files={"file": ("p.png", _png(), "image/png")}, data={"direct": "false"}, headers=_h(space))
    rid, audio = _recording(client, space)
    return space, {f"/files/{aid}": SECRET, lib.json()["url"]: _png(), f"/media/recordings/{rid}": audio}


def _sealed_on_disk() -> list:
    data_dir = deps.get_config().data_dir
    return [p for d in sealed_files.ROOTS for p in (data_dir / d).rglob("*") if p.is_file() and sealed_files.is_sealed(p)]


def _rotate(client) -> None:
    rotated = client.post("/auth/rotate-vault-key", json={"current_password": PASSWORD})
    assert rotated.status_code == 200, rotated.text
    client.headers.update({"X-Auth-Token": rotated.json()["token"]})
    _unlock(client)


def _read_all(client, space: str, notes: dict, spaced: dict) -> None:
    for url, data in notes.items():
        got = client.get(url)
        assert got.status_code == 200 and got.content == data, url
    for url, data in spaced.items():
        got = client.get(url, headers=_h(space))
        assert got.status_code == 200 and got.content == data, url


def test_every_kind_of_sealed_file_opens_after_one_rotation_and_after_a_second(signed_in):
    client = signed_in
    notes = _private_note_files(client)
    space, spaced = _space_files(client)
    sealed = {p: p.read_bytes() for p in _sealed_on_disk()}
    assert len(sealed) == 6  # two pictures and a file of private notes and a board, a space's file, upload, recording
    for _round in range(2):
        _rotate(client)
        _read_all(client, space, notes, spaced)
    assert all(p.read_bytes() != raw for p, raw in sealed.items())
    data_dir = deps.get_config().data_dir
    assert not (data_dir / sealed_rekey.MARKER).exists()
    assert not list(data_dir.rglob(sealed_files.TMP_GLOB))


def test_a_file_damaged_inside_is_left_and_the_move_still_finishes(folder, keys):
    old, new, _ = keys
    files = _plant(folder, old)
    hurt = folder / "recordings" / "r.webm"
    raw = bytearray(hurt.read_bytes())
    raw[len(sealed_files.MAGIC) + 4 + sealed_files._NONCE] ^= 1  # the first frame, not the last
    hurt.write_bytes(bytes(raw))
    assert sealed_rekey.begin(folder, old, new)
    assert sealed_rekey.carry(folder, old, new) == 0
    assert hurt.read_bytes() == bytes(raw)
    _all_read({p: d for p, d in files.items() if p != hurt}, new)
    assert not (folder / sealed_rekey.MARKER).exists()


def test_the_key_in_memory_follows_the_commit_even_when_the_walk_fails(folder, keys, monkeypatch):
    old, new, _ = keys
    _plant(folder, old)
    monkeypatch.setattr(sealed_rekey, "_sealed_paths", lambda data_dir: (_ for _ in ()).throw(PermissionError))
    swapped = []
    with pytest.raises(PermissionError):
        sealed_rekey.carry(folder, old, new, swap=lambda: swapped.append(True))
    assert swapped == [True]
