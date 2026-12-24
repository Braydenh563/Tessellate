"""Automatic category icons (owner, 2026-12-22): the app picks one from the
category's own words, keeps it, and never argues with the person's pick."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest
from sqlalchemy import select

from tessellate.ai import category_icons as matcher
from tessellate.core import deps
from tessellate.core.database import Category
from tessellate.core.emoji import icon_or_none
from tessellate.entry import category_icons


def _make(client, *names: str) -> None:
    for name in names:
        made = client.post("/categories", json={"name": name})
        assert made.status_code == 201


def _rows(client) -> dict:
    return {row["name"]: row for row in client.get("/categories").json()}


def _set(client, **preferences) -> None:
    saved = client.put("/preferences", json=preferences)
    assert saved.status_code == 200


def test_every_icon_in_the_table_is_an_icon_and_no_word_means_two_things():
    table = Path(matcher.__file__).parent / "data" / "category_icons.json"
    groups = json.loads(table.read_text(encoding="utf-8"))["groups"]
    words = [word for line in groups.values() for word in line.split()]
    assert sorted(set(words)) == sorted(words)
    assert all(icon_or_none(f"ph-{icon}") for line in groups for icon in line.split())


@pytest.mark.parametrize(
    ("name", "icon"),
    [("Gifts", "ph-gift"), ("Car", "ph-car"), ("Travel plans", "ph-airplane-tilt"), ("My recipes", "ph-cooking-pot")],
)
def test_a_name_gets_the_icon_it_says(client, name, icon):
    _make(client, name)
    row = _rows(client)[name]
    assert (row["icon"], row["icon_by"]) == (icon, "auto")


def test_nothing_fitting_keeps_the_dot(client):
    _make(client, "Zxqv")
    row = _rows(client)["Zxqv"]
    assert (row["icon"], row["icon_by"]) == (None, None)


def test_two_categories_do_not_share_one_while_another_fits(client):
    _make(client, "Car", "Cars")
    icons = [row["icon"] for name, row in _rows(client).items() if name != "Uncategorised"]
    assert len({icon for icon in icons if icon}) == len([icon for icon in icons if icon])


def test_the_notes_words_choose_when_the_name_says_nothing(client):
    for text in ("Baked sourdough bread, oven at 230", "Bread dough proved overnight", "Flour and yeast for the bread"):
        entry = client.post("/entries", json={"content": text}).json()
        client.put(f"/entries/{entry['id']}", json={"category": "Zxqv"})
    assert _rows(client)["Zxqv"]["icon_by"] == "auto"


def test_a_private_notes_words_are_never_read(client, session):
    entry = client.post("/entries", json={"content": "Bread"}).json()
    client.put(f"/entries/{entry['id']}", json={"category": "Zxqv"})
    from tessellate.core.database import Entry
    from tessellate.repo import categories as repo

    row = session.get(Entry, entry["id"])
    assert repo.newest_texts(session, row.category_id, 5, 100)
    row.is_private = True
    session.commit()
    assert repo.newest_texts(session, row.category_id, 5, 100) == []


def test_an_icon_once_chosen_stays_and_a_rename_asks_again(client, session, monkeypatch):
    _make(client, "Gifts")
    first = _rows(client)["Gifts"]
    with monkeypatch.context() as patched:
        patched.setattr(matcher, "from_name", lambda name: ["ph-car"])
        assert _rows(client)["Gifts"]["icon"] == first["icon"]
    client.put(f"/categories/{first['id']}", json={"name": "Garden"})
    assert _rows(client)["Garden"]["icon"] == "ph-plant"


def test_the_persons_pick_wins_survives_a_rename_and_null_gives_it_back(client):
    _make(client, "Gifts")
    gifts = _rows(client)["Gifts"]["id"]
    for sent, shown in (("ph-star", "ph-star"), ("🎈", "🎈"), ("dot", None)):
        body = client.put(f"/categories/{gifts}/icon", json={"icon": sent}).json()
        assert (body["icon"], body["icon_by"], body["picked"]) == (shown, "you", sent)
        client.put(f"/categories/{gifts}", json={"name": "Garden"})
        assert _rows(client)["Garden"]["icon"] == shown
    back = client.put(f"/categories/{gifts}/icon", json={"icon": None}).json()
    assert back["icon"] == "ph-plant"


def _options(client, **asked) -> dict:
    return client.get("/categories/icon-options", params=asked).json()


def test_the_sheet_is_offered_the_automatic_icon_and_the_others_that_fit(client):
    _make(client, "Car")
    row = _rows(client)["Car"]
    offered = _options(client, name="Car", category_id=row["id"])
    assert offered["automatic"] == row["icon"] and len(set(offered["fits"]) - {row["icon"]}) >= 1
    nothing = _options(client, name="Zxqv")
    assert nothing == {"automatic": None, "fits": []}


def test_a_name_being_typed_is_not_offered_an_icon_already_worn_first(client):
    _make(client, "Car")
    worn = _rows(client)["Car"]["icon"]
    offered = _options(client, name="Cars")
    assert offered["automatic"] not in (None, worn) and offered["fits"][-1] == worn


def test_a_tools_reading_of_the_list_writes_nothing(client, session):
    from tessellate.entry import manager_categories

    _make(client, "Gifts")
    manager_categories.all_categories(session)
    kept = session.scalar(select(Category.auto_icon).where(Category.name == "Gifts"))
    assert kept is None


def test_turning_it_off_returns_the_dots_and_keeps_the_picks(client):
    _make(client, "Gifts", "Car")
    client.put(f"/categories/{_rows(client)['Car']['id']}/icon", json={"icon": "ph-star"})
    _set(client, category_icons_auto=False)
    rows = _rows(client)
    assert (rows["Gifts"]["icon"], rows["Car"]["icon"]) == (None, "ph-star")
    _set(client, category_icons_auto=True)
    assert _rows(client)["Gifts"]["icon"] == "ph-gift"


class _Meaning:
    """The search model's shape: every phrase its own direction, and a name
    pointing at the group the test asks for."""

    def __init__(self, at: int, ready: bool = True) -> None:
        self.at, self.ready, self.asked = at, ready, 0

    def is_ready(self) -> bool:
        return self.ready

    def embed_many(self, texts):  # noqa: ANN001, ANN201
        return list(np.eye(len(texts), dtype=np.float32))

    def embed_text(self, _text):  # noqa: ANN001, ANN201
        self.asked += 1
        return np.eye(len(matcher.group_phrases()), dtype=np.float32)[self.at]


def test_the_search_model_chooses_what_the_words_did_not(client, session):
    _make(client, "Zxqv", "Gifts")
    _rows(client)
    assert category_icons.settle_by_meaning(session, _Meaning(3, ready=False)) == 0
    service = _Meaning(3)
    assert category_icons.settle_by_meaning(session, service) == 1
    assert service.asked == 1, "Gifts was settled by its name"
    session.expire_all()
    chosen = session.scalar(select(Category.auto_icon).where(Category.name == "Zxqv"))
    assert chosen in matcher._icons_of([3])
    assert category_icons.settle_by_meaning(session, service) == 0


def test_a_folder_copy_and_a_space_undo_carry_both_icons(session):
    from tessellate.entry import export_folder, manager

    category = manager.get_or_create_category(session, "Gifts")
    category.icon, category.auto_icon = "dot", "ph-gift"
    session.commit()
    row = next(r for r in export_folder._categories(session) if r["name"] == "Gifts")
    category.icon = category.auto_icon = None
    export_folder._categories_in(session, json.loads(json.dumps([row])))
    assert (category.icon, category.auto_icon) == ("dot", "ph-gift")


def test_the_default_is_on(app_state):
    assert deps.get_config().get_preference("category_icons_auto", True) is True
