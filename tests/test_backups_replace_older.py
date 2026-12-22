"""Audit 2026-12-22: backups made before a note was sealed keep its text readable.

`POST /backups/replace` takes a fresh backup first and only then deletes the ones named.
"""

from tessellate.core import backup, deps


def test_named_backups_are_replaced_by_a_fresh_one(client):
    old = [client.post("/backups").json()["name"] for _ in range(2)]
    done = client.post("/backups/replace", json={"names": old})
    assert done.status_code == 200, done.text
    assert done.json()["deleted"] == 2
    kept = client.get("/backups").json()
    assert [b["name"] for b in kept] == [done.json()["name"]]


def test_the_copies_in_the_second_folder_go_too(client, tmp_path):
    aside = tmp_path / "aside"
    aside.mkdir()
    deps.get_config().set_preference("backup_copy_dir", str(aside))
    old = client.post("/backups").json()["name"]
    assert (aside / old).exists()
    fresh = client.post("/backups/replace", json={"names": [old]}).json()
    assert [p.name for p in backup._snapshots(aside)] == [fresh["name"]]
    assert fresh["kept_elsewhere"] == ""


def test_nothing_is_deleted_when_the_fresh_backup_fails(client, monkeypatch):
    old = client.post("/backups").json()["name"]

    def full(*args, **kwargs):
        raise OSError(28, "No space left on device")

    monkeypatch.setattr(backup, "compress_file", full)
    refused = client.post("/backups/replace", json={"names": [old]})
    assert refused.status_code == 507
    kept = client.get("/backups").json()
    assert [b["name"] for b in kept] == [old]


def test_a_name_outside_the_backups_folder_is_left_alone(client):
    outside = deps.get_config().data_dir / "preferences.json"
    outside.touch()
    done = client.post("/backups/replace", json={"names": ["../preferences.json"]})
    assert done.status_code == 200 and done.json()["deleted"] == 0
    assert outside.exists()


def test_the_second_folder_keeps_its_copies_when_the_fresh_one_does_not_reach_it(client, tmp_path, monkeypatch):
    """Review 2026-12-22: ENOSPC there, and the only copies on that drive were still deleted."""
    aside = tmp_path / "aside"
    aside.mkdir()
    deps.get_config().set_preference("backup_copy_dir", str(aside))
    old = client.post("/backups").json()["name"]

    def full(*args, **kwargs):
        raise OSError(f"could not copy to {aside}: No space left on device")

    monkeypatch.setattr(backup, "_copy_aside", full)
    done = client.post("/backups/replace", json={"names": [old]}).json()
    assert (aside / old).exists()
    assert "No space left" in done["kept_elsewhere"]
    assert done["deleted"] == 1
