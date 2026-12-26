"""The Library's own files and recordings across a sync (L-general-4797, L-general-3191): a note used to arrive with a dead
picture. The pairs are `test_sync_segments.py`'s, `test_sync_carries_1222.py`'s (with keys) and `test_folder_sync_q34.py`'s."""

from __future__ import annotations

import json
import struct
import zlib
from datetime import timedelta
from pathlib import Path

import pytest
from sqlalchemy import select

from tessellate.core import file_hash, media_gc, sealed_files, selfcheck, sync_state, vault
from tessellate.core.database import MediaUpload, Recording
from tessellate.entry import manager, manager_purge, private_files, sync_bytes, sync_extras, sync_left
from tessellate.entry.bin import including_binned
from tessellate.entry.manager_private import set_private
from tests.test_folder_sync_q34 import settle, sync, two  # noqa: F401
from tests.test_sync_carries_1222 import keyed  # noqa: F401
from tests.test_sync_segments import Notebook, _at, pair  # noqa: F401

SOUND = b"\x1a\x45\xdf\xa3" + b"sound" * 400


def png(shade: int) -> bytes:
    def chunk(kind: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 0, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(bytes([0, shade]))) + chunk(b"IEND", b""))


def put(book: Notebook, name: str, data: bytes, minute: int = 1, **more: object) -> MediaUpload:
    (book.dir / "media").mkdir(exist_ok=True)
    (book.dir / "media" / name).write_bytes(data)
    row = MediaUpload(filename=name, original_name=more.pop("called", name), size_bytes=len(data), created_at=_at(minute),
                      updated_at=_at(minute), **more)
    book.session.add(row)
    book.session.commit()
    return row


def record(book: Notebook, name: str, data: bytes = SOUND, minute: int = 1, **more: object) -> Recording:
    (book.dir / "recordings").mkdir(exist_ok=True)
    (book.dir / "recordings" / name).write_bytes(data)
    more.setdefault("state", "saved")
    row = Recording(filename=name, mime="audio/webm", size_bytes=len(data), duration_ms=60_000, created_at=_at(minute),
                    updated_at=_at(minute), **more)
    book.session.add(row)
    book.session.commit()
    return row


def every(book: Notebook, model: type = MediaUpload) -> list:
    book.session.expire_all()
    with including_binned(book.session):
        return list(book.session.scalars(select(model).order_by(model.id)))


def change(book: Notebook, row: object, minute: int, **values: object) -> None:
    for name, value in {**values, "updated_at": _at(0) + timedelta(minutes=minute)}.items():
        setattr(row, name, value)
    book.session.commit()


def on_disk(book: Notebook, folder: str = "media") -> dict[str, bytes]:
    return {p.name: p.read_bytes() for p in (book.dir / folder).glob("*")} if (book.dir / folder).exists() else {}


# --- the Library's files -----------------------------------------------------------


def test_a_note_arrives_with_its_picture_and_a_second_pull_asks_for_nothing(pair):  # noqa: F811
    a, b, pull, links = pair
    put(b, "own.png", png(9))  # so the ids differ
    put(a, "boiler.png", png(1), called="Boiler plate.png", rating=4, flagged=True, tags='["house"]', properties='{"Room": "Cellar"}',
        caption="The plate", caption_edited=True, category_id=manager.get_or_create_category(a.session, "Repairs").id)
    a.write("Look at ![plate](/media/boiler.png)", 1)
    report = pull(b)
    assert report["error"] == "" and on_disk(b)["boiler.png"] == png(1)
    here = every(b)[1]
    assert (here.original_name, here.rating, here.flagged, here.tags, json.loads(here.properties), here.caption, here.caption_edited,
            here.size_bytes, here.created_at) == ("Boiler plate.png", 4, True, '["house"]', {"Room": "Cellar"}, "The plate", True,
                                                  len(png(1)), _at(1))
    assert b.session.get(manager.Category, here.category_id).name == "Repairs"
    asked = []
    links[b.dir].items = lambda kind, sids, me: asked.append(kind) or []
    links[b.dir].file = lambda sid, me: asked.append(sid)
    assert (pull(b)["applied"], asked, len(every(b))) == (0, [], 2)


def test_a_file_made_on_each_reaches_the_other_and_neither_comes_back(pair):  # noqa: F811
    a, b, pull, _ = pair
    put(a, "a.png", png(1))
    put(b, "b.pdf", b"%PDF-1.4 bill")
    for book in (b, a, b, a):
        pull(book)
    assert on_disk(a) == on_disk(b) == {"a.png": png(1), "b.pdf": b"%PDF-1.4 bill"}
    assert (len(every(a)), len(every(b))) == (2, 2)


def test_a_large_file_comes_in_pieces_and_one_cut_off_carries_on(pair, monkeypatch):  # noqa: F811
    a, b, pull, links = pair
    monkeypatch.setattr(sync_bytes, "PIECE", 100)
    data = png(1) + bytes(range(256)) * 4
    put(a, "long.png", data)
    a.write("Words first ![x](/media/long.png)", 1)
    whole, asked = links[b.dir].file, []

    def cut(sid: str, me: str) -> bytes | None:
        asked.append(int(sid.rpartition("|")[2]))
        if len(asked) == 3:
            raise ConnectionError("the wifi went")
        return whole(sid, me)

    links[b.dir].file = cut
    assert pull(b)["error"] and b.texts() == ["Words first ![x](/media/long.png)"]
    assert "long.png" not in on_disk(b) and len(every(b)) == 1
    pull(b)
    assert on_disk(b)["long.png"] == data
    assert asked[:4] == [0, 100, 200, 200] and max(asked) < len(data)
    assert not (b.dir / sync_bytes.PARTS).exists() or not list((b.dir / sync_bytes.PARTS).iterdir())


def test_what_one_sync_may_bring_is_bounded_and_the_rest_is_said_and_comes_next(pair, monkeypatch):  # noqa: F811
    a, b, pull, _ = pair
    monkeypatch.setattr(sync_bytes, "BUDGET", 1)
    for n in range(3):
        put(a, f"{n}.png", png(n))
    state = pull(b)
    assert state["coming"] == 2 and len(on_disk(b)) == 1
    assert "2 files are still to come" in sync_left.line(b.session, state)
    assert selfcheck.missing_files(b.session, b.dir)["count"] == 0
    pull(b)
    state = pull(b)
    assert state["coming"] == 0 and len(on_disk(b)) == 3 and "still to come" not in sync_left.line(b.session, state)
    (b.dir / "media" / "1.png").unlink()  # one lost later is lost, not coming
    assert selfcheck.missing_files(b.session, b.dir)["count"] == 1


def test_a_file_that_is_here_under_another_name_is_copied_not_sent(pair):  # noqa: F811
    a, b, pull, links = pair
    put(a, "a.png", png(1))
    put(b, "b.png", png(1))
    links[b.dir].file = lambda sid, me: pytest.fail("sent a file that was here")
    pull(b)
    assert on_disk(b) == {"a.png": png(1), "b.png": png(1)}


def test_bytes_that_are_not_what_was_promised_are_thrown_away(pair):  # noqa: F811
    a, b, pull, links = pair
    put(a, "a.png", png(1))
    whole = links[b.dir].file
    links[b.dir].file = lambda sid, me: b"x" * len(png(1))
    assert pull(b)["coming"] == 1 and on_disk(b) == {} and not list((b.dir / sync_bytes.PARTS).iterdir())
    links[b.dir].file = whole
    assert pull(b)["coming"] == 0 and on_disk(b) == {"a.png": png(1)}


@pytest.mark.parametrize("name", ["../../memorymap.db", "a/b.png", ".hidden", "x.PNG ", "", "a" * 150 + ".png"])
def test_a_name_that_is_not_a_stored_files_is_not_taken(pair, name):  # noqa: F811
    a, b, pull, links = pair
    put(a, "a.png", png(1))
    items = links[b.dir].items
    links[b.dir].items = lambda kind, sids, me: [{**x, "filename": name} if kind == "media" else x for x in items(kind, sids, me)]
    assert pull(b)["error"] == "" and every(b) == [] and on_disk(b) == {}


def test_only_the_librarys_own_files_are_served(pair):  # noqa: F811
    a, _, _, links = pair
    row = put(a, "a.png", png(1))
    sid = f"media|{a.device}:{row.id}"
    given = [sync_extras.file_bytes(a.session, a.dir, a.device, s) for s in (
        f"{sid}|0", f"{sid}|{len(png(1))}", f"{sid}|-1", f"{sid}|", f"media|{a.device}:99|0", f"entry|{a.device}:1|0", "media||0")]
    assert [g and g[0] for g in given] == [png(1), b"", None, None, None, None, None]


def test_a_picture_of_a_private_note_stays_home_marked_or_not(keyed):  # noqa: F811
    a, b, pull, keys = keyed
    row = put(a, "secret.png", png(1), called="scan of my passport.png")
    note = a.write("Passport ![x](/media/secret.png)", 1)
    set_private(a.session, note, True)
    a.session.commit()
    pull(b)
    assert len(b.notes()) == 1 and every(b) == [] and on_disk(b) == {}
    row = a.session.get(MediaUpload, row.id)
    row.in_private_note = False  # an older version left it unmarked, and the other computer answers without the key
    put(a, "plain.png", png(2))
    a.session.commit()
    pull(b)
    assert every(b) == [] and on_disk(b) == {}
    keys.at(a)
    assert private_files.flag_embedded(a.session) == 1
    a.session.commit()
    sync_state.pictures_checked(a.dir, True)
    pull(b)
    assert list(on_disk(b)) == ["plain.png"]
    assert "1 private Library file" in sync_left.said(a.session, "network")


def test_made_private_after_it_went_out_its_copy_is_sealed_with_its_note(keyed, monkeypatch):  # noqa: F811
    a, b, pull, _ = keyed
    put(a, "secret.png", png(1))
    put(a, "used.png", png(2))
    note = a.write("Passport ![x](/media/secret.png) ![y](/media/used.png)", 1)
    pull(b)
    assert len(on_disk(b)) == 2
    monkeypatch.setattr(private_files, "_path", lambda name, kind="attachment": b.dir / "media" / name)
    b.write("Mine ![y](/media/used.png)", 1)
    set_private(a.session, note, True)
    a.session.commit()
    pull(b)
    left = {r.filename: r for r in every(b)}
    assert left["secret.png"].in_private_note and sealed_files.is_sealed(b.dir / "media" / "secret.png")  # its note is private here too
    assert set(left) == {"secret.png", "used.png"}


def test_made_private_with_no_note_here_it_goes_for_good(pair):  # noqa: F811
    a, b, pull, _ = pair
    row = put(a, "secret.png", png(1))
    put(a, "used.png", png(2))
    pull(b)
    b.write("Mine ![y](/media/used.png)", 1)
    for held in every(a):
        held.in_private_note = True
    a.session.commit()
    pull(b)
    assert [r.filename for r in every(b)] == ["used.png"] and set(on_disk(b)) == {"used.png"}
    a.session.get(MediaUpload, row.id).in_private_note = False
    a.session.commit()
    pull(b)
    assert set(on_disk(b)) == {"secret.png", "used.png"}


def test_a_change_travels_and_changed_on_both_the_later_stands(pair):  # noqa: F811
    a, b, pull, _ = pair
    put(a, "a.png", png(1), called="one")
    pull(b)
    change(b, every(b)[0], 5, original_name="two", rating=3)
    pull(a)
    assert (every(a)[0].original_name, every(a)[0].rating) == ("two", 3)
    assert (pull(a)["applied"], pull(b)["applied"]) == (0, 0)
    change(a, every(a)[0], 10, original_name="three")
    change(b, every(b)[0], 20, original_name="four")
    assert pull(a)["conflicts"] == 1
    pull(b)
    assert every(a)[0].original_name == every(b)[0].original_name == "four"


def test_reading_the_words_in_a_picture_is_not_a_change(pair):  # noqa: F811
    a, _, _, _ = pair
    row = put(a, "a.png", png(1))
    row.ocr_text, row.caption = "BOILER", "a plate"
    a.session.commit()
    assert every(a)[0].updated_at == _at(1)
    row.rating = 2
    a.session.commit()
    assert every(a)[0].updated_at > _at(1)


def test_deleted_on_one_it_goes_to_the_bin_on_the_other_unless_it_is_used_or_changed_there(pair):  # noqa: F811
    a, b, pull, _ = pair
    for n, name in enumerate(("plain.png", "used.png", "changed.png")):
        put(a, name, png(n))
    pull(b)
    b.write("Mine ![y](/media/used.png)", 1)
    change(b, every(b)[2], 9, rating=5)
    for row in every(a):
        media_gc.to_bin(a.session, a.dir / "media", row)
        a.session.delete(row)
    a.session.commit()
    pull(b)
    assert set(on_disk(b)) == {"used.png", "changed.png"} == {r.filename for r in every(b)}
    assert list((b.dir / "undo-bin").rglob("file-0")) or list(b.dir.rglob("file-0"))


def test_through_the_folder(two, monkeypatch):  # noqa: F811
    a, b, folder = two
    monkeypatch.setattr(sync_bytes, "PIECE", 50)
    put(a, "a.png", png(1), called="a name nobody else may read")
    note = a.write("See ![x](/media/a.png)", 1)
    settle(a, b, folder)
    settle(a, b, folder)
    assert on_disk(b) == {"a.png": png(1)} and note.content in b.texts()
    for path in Path(folder).rglob("*"):
        assert path.is_dir() or (b"a name nobody" not in path.read_bytes() and png(1) not in path.read_bytes())
    row = every(a)[0]
    media_gc.to_bin(a.session, a.dir / "media", row)
    a.session.delete(row)
    a.session.commit()
    sync(a, folder)
    assert not [p for p in Path(folder).rglob("*.bin") if p.parent.name == f"tessellate-sync-{a.device}-files"]


# --- recordings --------------------------------------------------------------------

SAID = '[{"start": 0, "end": 900, "text": "The boiler man came", "speaker": "Sam"}]'


def test_a_recording_arrives_with_its_words_its_marks_and_its_note(pair):  # noqa: F811
    a, b, pull, _ = pair
    b.write("Takes the first id", 1)
    note = a.write("The visit", 1)
    first = record(a, "one.webm", title="Visit", segments=SAID, markers='[500, {"at": 700, "note": "the price"}]', entry_id=note.id, peaks="[1, 99]")
    record(a, "two.webm", SOUND + b"2", title="Shorter", source_id=first.id, derived="trimmed")
    record(a, "now.webm", state="recording")
    pull(b)
    one, two_ = every(b, Recording)
    assert on_disk(b, "recordings") == {"one.webm": SOUND, "two.webm": SOUND + b"2"}
    assert (one.title, json.loads(one.segments)[0]["text"], one.markers, one.peaks, one.state, one.duration_ms) == (
        "Visit", "The boiler man came", '[500, {"at": 700, "note": "the price"}]', "[1, 99]", "saved", 60_000)
    assert next(n for n in b.notes() if n.content == "The visit").id == one.entry_id
    assert (two_.source_id, two_.derived) == (one.id, "trimmed")
    assert pull(b)["applied"] == 0
    pull(a)
    assert (pull(a)["applied"], pull(b)["applied"], len(every(a, Recording))) == (0, 0, 3)


def test_what_a_deleted_private_note_showed_stays_home(keyed, tmp_path):  # noqa: F811
    a, b, pull, _ = keyed
    note = a.write("Doctor ![x](/media/scan.png)", 1)
    put(a, "scan.png", png(1))
    put(a, "plain.png", png(2))
    record(a, "one.webm", title="What the doctor said", entry_id=note.id)
    set_private(a.session, note, True)
    a.session.commit()
    manager_purge.purge_entries(a.session, [note], tmp_path / "none")
    a.session.commit()
    pull(b)
    assert [r.filename for r in every(b)] == ["plain.png"] and every(b, Recording) == []


def test_a_transcript_changed_on_both_keeps_the_words_that_lost_as_a_note(pair):  # noqa: F811
    a, b, pull, _ = pair
    record(a, "one.webm", title="Visit", segments=SAID)
    pull(b)
    change(a, every(a, Recording)[0], 10, segments=SAID.replace("came", "came at nine"))
    change(b, every(b, Recording)[0], 20, segments=SAID.replace("came", "came at ten"), markers='[{"at": 700, "note": "the price"}]')
    pull(a)
    pull(b)
    assert "at ten" in every(a, Recording)[0].segments and "at ten" in every(b, Recording)[0].segments
    kept = [t for t in a.texts() if "Visit, as it was on this computer" in t]
    assert len(kept) == 1 and "Sam: The boiler man came at nine" in kept[0] and kept[0] in b.texts()
    assert len(every(a, Recording)) == len(every(b, Recording)) == 1


def test_a_private_notes_recording_stays_home_and_one_made_private_later_stays_with_its_note(keyed):  # noqa: F811
    a, b, pull, _ = keyed
    note = a.write("Doctor", 1)
    record(a, "one.webm", title="What the doctor said", segments=SAID, entry_id=note.id)
    pull(b)
    assert len(on_disk(b, "recordings")) == 1
    set_private(a.session, note, True)
    a.session.commit()
    pull(b)
    [kept] = every(b, Recording)
    assert b.session.get(manager.Entry, kept.entry_id).is_private
    again = a.write("Dentist", 2)
    set_private(a.session, again, True)
    a.session.commit()
    record(a, "two.webm", SOUND + b"2", title="What the dentist said", entry_id=again.id)
    record(a, "three.webm", SOUND + b"3", title="Shop")
    pull(b)
    assert [r.title for r in every(b, Recording)][1:] == ["Shop"] and set(on_disk(b, "recordings")) == {"one.webm", "three.webm"}
    for held in a.session.scalars(select(Recording).where(Recording.title == "Shop")):
        held.entry_id = again.id
    a.session.commit()
    pull(b)
    assert len(every(b, Recording)) == 1 and set(on_disk(b, "recordings")) == {"one.webm"}
    assert "3 private recordings" in sync_left.said(a.session, "network")


def test_a_sound_that_is_not_one_is_not_kept(pair):  # noqa: F811
    a, b, pull, _ = pair
    record(a, "one.webm", b"<html>not a sound at all</html>")
    pull(b)
    assert on_disk(b, "recordings") == {}


def test_binned_and_put_back_travels(pair):  # noqa: F811
    a, b, pull, _ = pair
    record(a, "one.webm", title="Visit")
    pull(b)
    change(b, every(b, Recording)[0], 5, deleted_at=_at(5))
    pull(a)
    assert every(a, Recording)[0].deleted_at == _at(5) and len(on_disk(a, "recordings")) == 1
    change(a, every(a, Recording)[0], 9, deleted_at=None)
    pull(b)
    assert every(b, Recording)[0].deleted_at is None


def test_a_picture_that_waits_for_the_key_is_not_written_plain(pair):  # noqa: F811
    a, b, pull, _ = pair
    assert vault.key() is None
    put(a, "a.png", png(1))
    real = sync_bytes._missing  # noqa: SLF001

    def flagged(session, *rest):
        for row in session.scalars(select(MediaUpload)):
            row.in_private_note = True
        session.flush()
        return real(session, *rest)

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(sync_bytes, "_missing", flagged)
        assert pull(b)["coming"] == 1
    assert on_disk(b) == {} and file_hash.sha1(b.dir / "media" / "a.png") == ""
    assert sync_state.peer(b.dir, a.device)["coming"] == {"media": [every(b)[0].id]}
