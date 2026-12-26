"""One record not in order in a list from the other computer stops only itself (L-general-5502). What it says of its row
is not known, which is not the same as gone."""

from __future__ import annotations

import pytest

from tests.test_sync_bookmarks_1222 import rows, save, titles
from tests.test_sync_reminders_1222 import remind, said
from tests.test_sync_segments import pair  # noqa: F401
from tests.test_sync_spaces_1222 import note, places, space
from tessellate.core.database import EntryBookmark, EntryLink
from tessellate.entry import manager_links, moving, sync_extras, sync_pull
from tessellate.entry.sync_segments import digest
from tessellate.repo import bookmarks as repo


@pytest.fixture()
def spoil(monkeypatch):
    """`spoil(change)`: what the other computer says of itself is changed on the way out, in lists that come whole."""
    def set_to(change) -> None:  # noqa: ANN001
        real = sync_extras.manifest

        def bad(*args, **kwargs):  # noqa: ANN002, ANN003, ANN202
            out = real(*args, **kwargs)
            change(out)
            for name in ("reminder", "bookmark"):
                it = out[name]
                it.update(digest=digest([it["rows"], it["gone"]]), more_digest=digest(it["more"]))
            links, spaces = out["links"], out["spaces"]
            links["digest"] = digest([{k: links[k] for k in ("links", "gone", "replies", "kinds")}])
            spaces["digest"] = digest([{k: spaces[k] for k in ("items", "names")}])
            return out

        monkeypatch.setattr(sync_extras, "manifest", bad)

    return set_to


def _all_kinds(out: dict) -> None:
    out["links"]["links"].insert(0, {"from": 7})
    out["links"]["gone"].insert(0, "gone")
    out["links"]["replies"]["x"] = 7
    out["spaces"]["items"].insert(0, {"kind": "entry", "sid": "not one", "space": "x"})
    for name in ("reminder", "bookmark"):
        out[name]["rows"].insert(0, {"sid": "nobody:1", "had": []})
        out[name]["rows"].insert(0, "a word")
        out[name]["gone"].insert(0, {"sid": 5})


def test_the_rest_of_every_list_still_comes(pair, spoil):  # noqa: F811
    a, b, pull, _ = pair
    one, two = note(a, "roses", 1), note(a, "tulips", 1)
    save(a, "seeds"), remind(a, "order bulbs")
    manager_links.create_link(a.session, one, two, reason="same bed")
    moving.to_space(a.session, space(a), [two.id])
    a.session.commit()
    spoil(_all_kinds)
    assert pull(b)["error"] == sync_pull.LEFT_OUT
    assert titles(b) == ["Seeds"] and said(b) == ["order bulbs"]
    assert b.session.query(EntryLink).count() == 1
    assert places(b) == {"roses": "default", "tulips": "Garden"}


@pytest.mark.parametrize("bad", ["a word", {"had": 5}])
def test_a_row_whose_line_cannot_be_read_stays_as_it_was(pair, spoil, bad):  # noqa: F811
    """Not taken as deleted, not brought back where it was deleted here, nor put back on what it was taken off here."""
    a, b, pull, _ = pair
    on = note(a, "roses", 1)
    for page in ("seeds", "pots"):
        repo.attach_to_entry(a.session, on.id, save(a, page).id)
    a.session.commit()
    pull(b)
    assert b.session.query(EntryBookmark).count() == 2
    here, gone = (next(r for r in rows(b) if r.title == title) for title in ("Seeds", "Pots"))
    repo.detach_from_entry(b.session, b.notes()[0].id, here.id)
    repo.delete(b.session, gone.id)
    repo.purge(b.session, gone)
    b.session.commit()
    now = {"bad": True}

    def change(out: dict) -> None:
        if now["bad"]:
            out["bookmark"]["rows"] = [bad if isinstance(bad, str) else {**x, **bad} for x in out["bookmark"]["rows"]]
            out["bookmark"]["more"]["on"] = {**{k: 5 for k in out["bookmark"]["more"]["on"]}, "nobody:1": []}

    spoil(change)
    assert pull(b)["error"] == sync_pull.LEFT_OUT and titles(b) == ["Seeds"]
    now["bad"] = False
    assert pull(b)["error"] == "" and titles(b) == ["Seeds"]
    assert b.session.query(EntryBookmark).count() == 0


def test_the_time_a_record_has_not_is_not_taken_for_one(pair, spoil):  # noqa: F811
    a, b, pull, _ = pair
    save(a, "seeds"), save(a, "pots")
    spoil(lambda out: out["bookmark"]["rows"][0].pop("at"))
    assert pull(b)["error"] == sync_pull.LEFT_OUT and titles(b) == ["Pots"]
