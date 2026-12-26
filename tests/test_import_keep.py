"""Google Keep's notes come in from a Takeout zip, once, as they were (`entry/keep_import.py`)."""

import io
import json
import zipfile

import pytest

PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 40
MADE = 1688465700123456  # 2023-07-04 10:15:00.123456 UTC


def _note(**fields) -> str:
    return json.dumps({"color": "DEFAULT", "isTrashed": False, "isPinned": False, "isArchived": False, "textContent": "",
                       "title": "", "createdTimestampUsec": MADE, **fields})


def _takeout(members: dict) -> bytes:
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as archive:
        for name, data in members.items():
            archive.writestr(f"Takeout/{name}", data)
    return out.getvalue()


def _send(client, members: dict, **params) -> dict:
    sent = client.post("/import/app", params={"source": "keep", **params}, files=[("files", ("takeout.zip", _takeout(members)))])
    assert sent.status_code < 300, sent.text
    return sent.json()


def _entry(client, note_id: int) -> dict:
    return client.get(f"/entries/{note_id}").json()


def test_a_keep_note_comes_in_as_it_was(client):
    note = _note(
        title="Garden wall", textContent="Lime mortar.\nSee https://a.example/x", isPinned=True, color="YELLOW",
        labels=[{"name": "House jobs"}],
        attachments=[{"filePath": "pic.jpeg", "mimetype": "image/jpeg"}, {"filePath": "gone.png", "mimetype": "image/png"}],
        annotations=[{"title": "Seen", "url": "https://a.example/x"}, {"title": "How [to]", "url": "https://b.example/y"},
                     {"title": "Bad", "url": "javascript:alert(1)"}],
    )
    sent = _send(client, {"Keep/Garden wall.json": note, "Keep/Garden wall.html": "<p>twin</p>", "Keep/pic.jpg": PNG})
    assert (sent["imported"], sent["attachments"], sent["found"]) == (1, 1, 1)
    kept = _entry(client, sent["ids"][0])
    assert kept["content"] == "# Garden wall\n\nLime mortar.\nSee https://a.example/x\n\n[How (to)](https://b.example/y)"
    assert (kept["pinned"], kept["colour"], kept["created_at"][:19]) == (True, "amber", "2023-07-04T10:15:00")
    assert any("house" in tag.lower() for tag in kept["tags"])


def test_a_list_is_tasks_and_an_archived_note_stays_archived(client, session):
    from tessellate.core.database import Entry

    note = _note(listContent=[{"text": "Milk", "isChecked": True}, {"text": "Eggs\nsix", "isChecked": False}], isArchived=True)
    [note_id] = _send(client, {"Keep/2023.json": note})["ids"]
    row = session.get(Entry, note_id)
    assert row.content == "- [x] Milk\n- [ ] Eggs six"
    assert row.archived_at is not None and not row.pinned


def test_a_later_takeout_adds_only_what_is_new(client):
    first = _send(client, {"Keep/a.json": _note(title="One")})
    again = _send(client, {"Keep/renamed.json": _note(title="One, changed"), "Keep/b.json": _note(title="Two", createdTimestampUsec=MADE + 1)})
    assert (first["imported"], again["imported"], again["already"]) == (1, 1, 1)


def test_the_bin_and_the_rest_of_a_takeout_stay_out(client):
    sent = _send(client, {
        "Keep/old.json": _note(title="Old", isTrashed=True), "Keep/blank.json": _note(), "Keep/torn.json": "{",
        "Tasks/Tasks.json": json.dumps({"kind": "tasks#taskLists", "items": []}), "Keep/Labels.txt": "House jobs",
    }, dry_run=True)
    assert sent["found"] == 0
    assert sorted(why.split(": ")[1] for why in sent["skipped"]) == ["empty", "in Google Keep’s bin", "not a file that can be read"]


@pytest.mark.parametrize("fields", [
    {"textContent": 5, "title": ["x"], "labels": "no", "listContent": {"a": 1}, "attachments": [3], "annotations": [None], "color": 7},
    {"title": "Far", "createdTimestampUsec": 10**30}, {"title": "Word", "createdTimestampUsec": "soon"},
    {"title": "Up", "attachments": [{"filePath": "../../../etc/passwd"}, {"filePath": "/etc/passwd"}]},
])
def test_a_damaged_note_never_stops_the_import(client, fields):
    sent = _send(client, {"Keep/odd.json": _note(**fields), "Keep/ok.json": _note(title="Fine", createdTimestampUsec=MADE + 5)})
    assert sent["imported"] >= 1 and sent["attachments"] == 0


def test_a_picture_on_its_own_is_a_note(client):
    sent = _send(client, {"Keep/2023-07-04.json": _note(attachments=[{"filePath": "a.png"}]), "Keep/a.png": PNG})
    assert (sent["imported"], sent["attachments"]) == (1, 1)


def test_the_preview_reads_as_words_and_does_not_say_the_title_twice(client):
    note = _note(title="Market", textContent="**Early**, by 8.", listContent=[{"text": "Milk", "isChecked": True}, {"text": "Eggs"}])
    [row] = _send(client, {"Keep/m.json": note}, dry_run=True)["notes"]
    assert (row["title"], row["snippet"]) == ("Market", "Early, by 8. Milk · Eggs")


def test_two_photographs_without_a_time_are_two_notes(client):
    def bare(picture):
        return _note(createdTimestampUsec=None, attachments=[{"filePath": picture}])

    members = {"Keep/a.json": bare("a.png"), "Keep/a.png": PNG + b"a", "Keep/b.json": bare("b.png"), "Keep/b.png": PNG + b"b"}
    assert len(_send(client, members)["ids"]) == 2
    assert _send(client, members)["already"] == 2


def test_two_notes_of_one_moment_are_both_kept(client):
    """A bulk import into Keep can stamp many notes with one time."""
    members = {"Keep/a.json": _note(title="Bread"), "Keep/b.json": _note(title="Soup")}
    assert len(_send(client, members)["ids"]) == 2
    assert _send(client, members)["already"] == 2


def test_a_note_that_is_only_a_title_comes_in(client):
    said = json.dumps({"title": "Wifi on the fridge", "isTrashed": False, "createdTimestampUsec": MADE})
    assert len(_send(client, {"Keep/a.json": said})["ids"]) == 1


def test_a_pages_address_cannot_write_a_second_link(client):
    note = _note(title="Read", annotations=[{"title": "Page", "url": "https://a.example/\n\n[c](javascript:alert(1)"}])
    [made] = _send(client, {"Keep/a.json": note})["ids"]
    assert "](javascript" not in _entry(client, made)["content"]
