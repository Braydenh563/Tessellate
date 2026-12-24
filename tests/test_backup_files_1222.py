"""A backup holds the pictures, files and recordings, and a restore brings them back (L-general-4645).

It was the database alone: a picture deleted after a backup came back as a
note that said "this image was removed". Each test is a round trip through the
app's own routes, with the files looked at afterwards.
"""

from __future__ import annotations

import contextlib
import errno
import io
import json
import os
import shutil
import tempfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from tessellate.core import backup, backup_files, deps

PNG = b"\x89PNG\r\n\x1a\n" + b"a picture of a fern" * 40
OLD = 7200


def _data() -> Path:
    return Path(deps.get_config().data_dir)


def _settle() -> None:
    """Every file as if it had been there for two hours, so the store links it."""
    for name in backup_files.FOLDERS:
        for path in (_data() / name).rglob("*"):
            if path.is_file():
                stat = path.stat()
                os.utime(path, (stat.st_atime - OLD, stat.st_mtime - OLD))


def _picture(client, data: bytes = PNG) -> dict:
    made = client.post("/media/upload", files={"file": ("fern.png", io.BytesIO(data), "image/png")})
    assert made.status_code in (200, 201), made.text
    return made.json()


def _seed(client) -> dict:
    picture = _picture(client)
    note = client.post("/entries", json={"content": f"the fern ![fern]({picture['url']})"}).json()
    kept = client.post(f"/entries/{note['id']}/files", files={"file": ("plan.txt", io.BytesIO(b"water weekly"), "text/plain")})
    assert kept.status_code in (200, 201), kept.text
    file = next((_data() / "uploads").iterdir())
    skill = _data() / "skills" / "fern.md"
    skill.parent.mkdir(exist_ok=True)
    skill.write_text("care for ferns", encoding="utf-8")
    recording = _data() / "recordings" / "talk.webm"
    recording.parent.mkdir(exist_ok=True)
    recording.write_bytes(b"spoken words" * 20)
    return {"media": _data() / picture["url"].strip("/"), "upload": file, "skill": skill, "recording": recording, "picture": picture, "note": note}


def _back_up(client) -> dict:
    name = client.post("/backups").json()["name"]
    return next(row for row in client.get("/backups").json() if row["name"] == name)


def _restore(client, name: str) -> dict:
    answer = client.post("/backups/restore", json={"name": name})
    assert answer.status_code == 200, answer.text
    return answer.json()


def _objects() -> list[Path]:
    return [p for p in (_data() / "backups" / backup_files.STORE).glob("*/*") if p.is_file()]


@pytest.mark.parametrize("settled", [True, False])
def test_everything_deleted_after_a_backup_comes_back_with_it(client, settled):
    made = _seed(client)
    before = {kind: made[kind].read_bytes() for kind in ("media", "upload", "skill", "recording")}
    if settled:
        _settle()
    row = _back_up(client)
    assert row["files"] == 4 and row["files_missing"] == 0
    assert row["files_bytes"] == sum(len(data) for data in before.values())

    answer = client.delete(f"/media/{made['picture']['id']}")
    assert answer.status_code == 200
    for kind in ("upload", "recording"):
        made[kind].unlink()
    made["skill"].write_text("changed by hand", encoding="utf-8")
    shutil.rmtree(_data() / "undo-bin")

    answer = _restore(client, row["name"])
    assert (answer["files"], answer["missing"]) == (4, 0)
    assert {kind: made[kind].read_bytes() for kind in before} == before
    assert client.get(made["picture"]["url"]).content == PNG


def test_a_restore_can_itself_be_undone_files_and_all(client):
    made = _seed(client)
    first = _back_up(client)["name"]
    made["skill"].write_text("the newer words", encoding="utf-8")
    _restore(client, first)
    assert made["skill"].read_text(encoding="utf-8") == "care for ferns"
    safety = next(row for row in client.get("/backups").json() if row["origin"] == "restore")
    _restore(client, safety["name"])
    assert made["skill"].read_text(encoding="utf-8") == "the newer words"


def test_the_same_picture_is_stored_once_and_takes_no_room_while_it_is_in_the_notebook(client):
    made = _seed(client)
    _picture(client)  # the same bytes under a second name
    _settle()
    for _ in range(3):
        _back_up(client)
    same = [p for p in _objects() if p.read_bytes() == PNG]
    assert len(same) == 1
    assert same[0].stat().st_nlink >= 2, "it is the notebook's own file under a second name"
    assert backup_files.space(_data() / "backups")["only_in_backups_bytes"] == len(b"care for ferns")
    made["media"].unlink()
    assert same[0].read_bytes() == PNG


def test_a_file_copied_while_new_is_linked_by_a_later_backup(client):
    made = _seed(client)
    _back_up(client)
    kept = next(p for p in _objects() if p.read_bytes() == PNG)
    assert not kept.samefile(made["media"])
    #: The clock moves, not the file: its time is what says it is unchanged.
    stat = made["media"].stat()
    listed = backup_files.read_list(backup.backup_files(_data())[0])
    rel = made["media"].relative_to(_data()).as_posix()
    os.utime(made["media"], ns=(stat.st_atime_ns, stat.st_mtime_ns - OLD * 10**9))
    listed[rel][2] = made["media"].stat().st_mtime_ns
    backup_files.write_list(backup.backup_files(_data())[0], listed)
    _back_up(client)
    assert kept.samefile(made["media"])


def test_a_deleted_backup_takes_only_the_files_no_other_backup_names(client):
    made = _seed(client)
    first = _back_up(client)["name"]
    made["recording"].write_bytes(b"a second take" * 9)
    second = _back_up(client)["name"]
    held = {p.read_bytes() for p in _objects()}
    assert {PNG, b"spoken words" * 20, b"a second take" * 9} <= held
    answer = client.delete(f"/backups/{first}")
    assert answer.status_code == 200
    held = {p.read_bytes() for p in _objects()}
    assert PNG in held and b"a second take" * 9 in held and b"spoken words" * 20 not in held
    client.delete(f"/backups/{second}")
    assert _objects() == [] and not list((_data() / "backups").glob("*.json"))


def test_a_pruned_backup_takes_its_files_too(client):
    made = _seed(client)
    _back_up(client)
    made["recording"].write_bytes(b"a second take" * 9)
    config = deps.get_config()
    backup.backup_now(config.db_path, config.data_dir, keep=1, origin="manual")
    assert b"spoken words" * 20 not in {p.read_bytes() for p in _objects()}


def test_an_unreadable_list_keeps_every_stored_file(client):
    _seed(client)
    first, second = _back_up(client)["name"], _back_up(client)["name"]
    backup_files.list_path(_data() / "backups" / first).write_text("{ torn", encoding="utf-8")
    before = len(_objects())
    client.delete(f"/backups/{second}")
    assert len(_objects()) == before


def test_a_backup_from_before_the_lists_finds_its_picture_elsewhere(client):
    """An old backup has the database alone. What its notes name is looked for in the other backups and
    in the bin, and what nobody has is counted, not passed over."""
    made = _seed(client)
    old = _data() / "backups" / _back_up(client)["name"]
    backup_files.forget(old)
    assert next(r for r in client.get("/backups").json() if r["name"] == old.name)["files"] is None
    client.delete(f"/media/{made['picture']['id']}")  # its bytes are in the bin only
    made["upload"].unlink()
    answer = _restore(client, old.name)
    assert made["media"].read_bytes() == PNG
    assert answer["files"] == 1 and answer["missing"] == 1


def test_a_full_disk_says_what_the_backup_lacks_and_loses_nothing(client, monkeypatch):
    made = _seed(client)

    def full(*_args, **_kwargs):
        raise OSError(errno.ENOSPC, "No space left on device")

    monkeypatch.setattr(backup_files, "_copy_in", full)
    row = _back_up(client)
    assert row["files"] == 0 and row["files_missing"] == 4
    assert made["media"].read_bytes() == PNG


def test_a_restore_that_could_not_keep_the_file_it_replaces_changes_nothing(client, monkeypatch):
    made = _seed(client)
    name = _back_up(client)["name"]
    client.post("/entries", json={"content": "written after"})
    made["skill"].write_text("the newer words", encoding="utf-8")

    def full(*_args, **_kwargs):
        raise OSError(errno.ENOSPC, "No space left on device")

    monkeypatch.setattr(backup_files, "_copy_in", full)
    answer = TestClient(client.app, raise_server_exceptions=False).post("/backups/restore", json={"name": name})
    assert answer.status_code == 507, answer.text
    assert "nothing was changed" in answer.json()["detail"]
    assert made["skill"].read_text(encoding="utf-8") == "the newer words"
    assert any(e["content"] == "written after" for e in client.get("/entries").json())
    assert not list(_data().glob(f"{backup_files.STAGING_PREFIX}*"))


class Killed(BaseException):
    pass


def test_a_restore_killed_after_the_swap_is_finished_at_the_next_start(client, monkeypatch):
    made = _seed(client)
    name = _back_up(client)["name"]
    client.delete(f"/media/{made['picture']['id']}")
    made["upload"].unlink()
    config = deps.get_config()

    def killed(_staged):
        raise Killed

    deps.get_db().engine.dispose()
    with monkeypatch.context() as cut:
        cut.setattr(backup_files, "place", killed)
        #: A killed process cleans nothing up either.
        cut.setattr(backup_files, "staging", lambda at, _db: contextlib.nullcontext(Path(tempfile.mkdtemp(prefix=backup_files.STAGING_PREFIX, dir=at))))
        with pytest.raises(Killed):
            backup.restore_backup(name, config.db_path, config.data_dir)
    assert not made["media"].exists(), "the notebook is the backup's and the picture is not back yet"

    from tessellate.api.app import _finish_restore

    deps.reload_db()
    _finish_restore()
    assert made["media"].read_bytes() == PNG and made["upload"].read_bytes() == b"water weekly"
    assert not list(_data().glob(f"{backup_files.STAGING_PREFIX}*"))


def test_a_restore_killed_before_the_swap_leaves_the_files_alone(client):
    made = _seed(client)
    left = _data() / f"{backup_files.STAGING_PREFIX}abc"
    left.mkdir()
    (left / "0").write_bytes(b"from the backup")
    rows = [["0", made["skill"].relative_to(_data()).as_posix()]]
    (left / backup_files.PENDING).write_text(json.dumps({"db": [1], "files": rows}), encoding="utf-8")
    assert backup_files.finish_interrupted(_data(), Path(deps.get_config().db_path)) is None
    assert made["skill"].read_text(encoding="utf-8") == "care for ferns" and not left.exists()


def test_a_list_that_names_a_place_outside_the_notebook_writes_nothing_there(client):
    made = _seed(client)
    name = _back_up(client)["name"]
    at = _data() / "backups" / name
    files = backup_files.read_list(at)
    row = files[made["media"].relative_to(_data()).as_posix()]
    files["media/../../outside.png"] = row
    files["config.json"] = row
    settings = _data() / "config.json"
    before = settings.read_bytes() if settings.exists() else None
    backup_files.write_list(at, files)
    _restore(client, name)
    assert not (_data().parent / "outside.png").exists()
    assert (settings.read_bytes() if settings.exists() else None) == before


def test_a_stored_file_that_went_bad_is_not_put_over_a_good_one(client):
    made = _seed(client)
    name = _back_up(client)["name"]
    kept = next(p for p in _objects() if p.read_bytes() == PNG)
    kept.write_bytes(b"x" * len(PNG))
    made["media"].write_bytes(PNG + b"edited since")
    answer = _restore(client, name)
    assert answer["missing"] == 1
    assert made["media"].read_bytes() == PNG + b"edited since"


def test_the_copy_folder_gets_the_files_and_drops_them_with_the_backup(client, tmp_path):
    aside = tmp_path / "stick"
    aside.mkdir()
    deps.get_config().set_preference("backup_copy_dir", str(aside))
    _seed(client)
    row = _back_up(client)
    held = [p for p in (aside / backup_files.STORE).glob("*/*")]
    assert row["copied_to"] and len(held) == 4
    config = deps.get_config()
    for path in (_data() / "media").iterdir():
        path.unlink()
    backup.backup_now(config.db_path, config.data_dir, keep=1, origin="manual")
    assert len(list((aside / backup_files.STORE).glob("*/*"))) == 3


def test_an_update_does_not_read_every_file_before_the_first_screen(client, monkeypatch):
    _seed(client)
    config = deps.get_config()
    monkeypatch.setattr(backup_files, "collect", lambda *_: pytest.fail("the start waited for the files"))
    made = backup.backup_now(config.db_path, config.data_dir, origin="update")
    assert backup.list_backups(config.data_dir)[0]["name"] == made.name
    assert backup.list_backups(config.data_dir)[0]["files"] is None


def test_the_summary_says_what_files_a_backup_brings(client):
    made = _seed(client)
    name = _back_up(client)["name"]
    kept = client.get("/backups/summary", params={"name": name}).json()
    assert kept["files"] == {"held": 4, "lost": 0}
    backup_files.forget(_data() / "backups" / name)
    made["upload"].unlink()
    old = client.get("/backups/summary", params={"name": name}).json()
    assert old["files"] == {"held": None, "lost": 1}


def test_a_damaged_backup_is_said_to_hold_nothing_rather_than_failing(client):
    """The restore confirm asks for this: it named a sentence where an error type belongs, so a damaged file was a crash."""
    name = _back_up(client)["name"]
    kept = _data() / "backups" / name
    kept.write_bytes(kept.read_bytes()[:200])
    said = client.get("/backups/summary", params={"name": name})
    assert said.status_code == 200, said.text
    assert said.json()["backup"] is None and said.json()["files"] == {"held": None, "lost": 0}
