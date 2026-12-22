"""A `#tag` in the words is a tag however the words came: an edit, an import, a folder of notes
(L-general-4616, 4629), and the folders of a vault are categories with their family (L-general-4632)."""

from __future__ import annotations

import io
import json
import zipfile

import pytest

from tessellate.core.database import Entry
from tessellate.entry import app_import, manager
from tessellate.entry.import_folders import folders_of
from tessellate.entry.tagnames import follow_words


def _new(client, content: str, tags: list[str] | None = None) -> int:
    return client.post("/entries", json={"content": content, "tags": tags or [], "category": "Home", "inline_tags": True}).json()["id"]


def _edit(client, entry_id: int, **body) -> list[str]:
    reply = client.put(f"/entries/{entry_id}", json=body)
    assert reply.status_code == 200, reply.text
    return reply.json()["tags"]


def test_a_tag_typed_in_an_edit_is_a_tag_and_found(client) -> None:
    made = _new(client, "Swam a mile")
    assert _edit(client, made, content="Swam a mile #laterday", tags=[]) == ["laterday"]
    assert [h["id"] for h in client.get("/search", params={"q": "#laterday"}).json()["hits"]] == [made]


def test_a_tag_whose_word_went_goes_and_the_rest_stay(client) -> None:
    made = _new(client, "Swam a mile #swi", ["sport"])
    assert sorted(_edit(client, made, content="Swam a mile #swimming")) == ["sport", "swimming"]


def test_a_chip_taken_off_by_hand_stays_off(client) -> None:
    made = _new(client, "Swam a mile #swim")
    assert _edit(client, made, tags=[]) == []
    assert _edit(client, made, content="Swam two miles #swim", tags=[]) == []


def test_an_edit_that_names_no_new_tag_leaves_the_tags_alone(client, session) -> None:
    made = _new(client, "Swam a mile", ["sport"])
    assert _edit(client, made, content="Swam two miles") == ["sport"]
    assert client.get(f"/entries/{made}").json()["tags"] == ["sport"]


def test_an_undo_that_hands_back_both_is_kept_as_given(session) -> None:
    entry = manager.create_entry(session, "Plain", tags=[])
    manager.update_entry(session, entry, content="Plain #pool", tags=["kept"])
    assert manager.entry_tags(entry) == ["kept"]


@pytest.mark.parametrize(("before", "after", "tags", "want"), [
    ("", "#a1", [], ["a1"]),
    ("#Swim", "#swim again", ["Swim"], ["Swim"]),
    ("#swim #swim", "#swim", ["swim"], ["swim"]),
    ("`#code`", "`#code` #real", [], ["real"]),
    (None, None, ["x"], ["x"]),
])
def test_follow_words(before, after, tags, want) -> None:
    assert follow_words(tags, before, after) == want


def _upload(client, path: str, files: dict[str, str]):
    return client.post(path, files=[("files", (name, io.BytesIO(text.encode()), "text/markdown")) for name, text in files.items()])


def test_an_import_reads_the_tags_in_the_words(client, session) -> None:
    note = "---\ntags: [diary]\n---\nWent to the pool. #swim #diary"
    assert _upload(client, "/import/app?source=obsidian", {"v/pool.md": note}).status_code == 201
    assert _upload(client, "/import/markdown", {"swimlog.md": "Lengths. #swim #pool"}).status_code == 201
    tags = [json.loads(e.tags) for e in session.query(Entry).order_by(Entry.id)]
    assert tags == [["diary", "swim"], ["swim", "pool"]]


VAULT = {
    "vault/Uni/Biology/Cells.md": "Cells divide.",
    "vault/Uni/Inbox/Loose.md": "A loose page.",
    "vault/Top.md": "At the top.",
    "vault/Work/Said.md": "---\ncategory: Jobs\n---\nThe note said where.",
}


def _zipped(members: dict[str, str]) -> bytes:
    held = io.BytesIO()
    with zipfile.ZipFile(held, "w") as archive:
        for name, text in members.items():
            archive.writestr(zipfile.ZipInfo(name, date_time=(2026, 10, 1, 12, 0, 0)), text)
    return held.getvalue()


def _categories(session) -> dict[str, str]:
    return {e.source_path.rsplit("/", 1)[-1]: manager.category_name_for(session, e) for e in session.query(Entry)}


def test_the_folders_of_a_vault_are_its_categories(client, session) -> None:
    seen = _upload(client, "/import/app?source=obsidian&dry_run=1", VAULT).json()["notes"]
    assert {n["title"]: n["folder"] for n in seen} == {"Cells": "Uni/Biology", "Loose": "Uni", "Top": "", "Said": ""}
    assert _upload(client, "/import/app?source=obsidian", VAULT).status_code == 201
    assert _categories(session) == {"Cells.md": "Uni/Biology", "Loose.md": "Uni", "Top.md": manager.UNCATEGORISED, "Said.md": "Jobs"}


def test_folder_names_can_be_left_out(client, session) -> None:
    assert _upload(client, "/import/app?source=obsidian&folders=0", VAULT).status_code == 201
    assert set(_categories(session).values()) == {manager.UNCATEGORISED, "Jobs"}


def test_folders_that_share_no_top_folder_are_all_kept() -> None:
    assert folders_of(["Uni/Biology/a.md", "Work/b.md"]) == {"Uni/Biology/a.md": "Uni/Biology", "Work/b.md": "Work"}
    long = app_import.Imported(key="k", title="t", body="b", hint="/".join(["A long folder name"] * 4))
    assert app_import.kept_under(long) == "A long folder name/A long folder name"


def test_plain_markdown_keeps_its_folders_too(client, session) -> None:
    assert _upload(client, "/import/markdown", VAULT).status_code == 201
    assert _categories(session) == {"Cells.md": "Uni/Biology", "Loose.md": "Uni", "Top.md": manager.UNCATEGORISED, "Said.md": "Jobs"}
    seen = {n["title"]: n["folder"] for n in client.post("/import/markdown/preview", files=[("files", ("v.zip", _zipped(VAULT), "application/zip"))]).json()["notes"]}
    assert seen == {"Cells": "Uni/Biology", "Loose": "Uni", "Top": "", "Said": ""}


def test_plain_markdown_can_leave_the_folders_out(client, session) -> None:
    files = [("files", (name, io.BytesIO(text.encode()), "text/markdown")) for name, text in VAULT.items()]
    came = client.post("/import/markdown", files=files, data={"folders": "0"})
    assert came.status_code == 201
    assert set(_categories(session).values()) == {manager.UNCATEGORISED, "Jobs"}
