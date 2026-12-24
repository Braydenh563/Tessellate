"""What comes from the other computer in a shape it never sends (review, 2026-12-22): a hostile line raised inside a pull
and stopped every sync after it. Each part of what is sent is spoiled in turn, with a digest that agrees with it: a pull
then ends well, or says that something was left out or arrived damaged. It never stops part way, and what is in order
beside the spoiled one still arrives. Times are stamped, never read off the clock.
"""

from __future__ import annotations

import copy
import json
from collections.abc import Callable, Iterator

import pytest
from sqlalchemy import select

from tests.test_sync_bookmarks_1222 import save
from tests.test_sync_private_moves_1222 import board
from tests.test_sync_segments import Notebook, _at, pair  # noqa: F401
from tests.test_sync_spaces_1222 import document, note, space
from tessellate.core import sync_state
from tessellate.core.database import Attachment, Document, Entry, EntryBookmark, EntryLink, Reminder, WhiteboardNode, WhiteboardSketch
from tessellate.entry import manager, sync_extras, sync_extras_apply, sync_pull, sync_rows, sync_segments

SAID = ("", sync_pull.LEFT_OUT, sync_segments.DAMAGED)
JUNK = (None, True, -1, 10**30, 1.5, "", "\u00b2:\u00b2", "\ud800", "0:1", [], [1], [None, {"a": [1]}], {}, {"a": 1})


def spoiled(value: object, depth: int = 3) -> Iterator[Callable[[object], None]]:
    """Ways to spoil `value` in place: each of its parts, down to `depth`, replaced by each piece of junk or gone."""
    parts = value.items() if isinstance(value, dict) else enumerate(value[:2]) if isinstance(value, list) else ()
    for key, part in list(parts):
        for junk in JUNK:
            yield lambda at, key=key, junk=junk: at.__setitem__(key, copy.deepcopy(junk))
        yield lambda at, key=key: at.pop(key)
        if depth > 1:
            for spoil in spoiled(part, depth - 1):
                yield lambda at, key=key, spoil=spoil: spoil(at[key])


def filled(a: Notebook) -> None:
    """One of each kind there is, joined to each other."""
    space(a)
    one, two = note(a, "prune the roses", 1, "garden"), note(a, "water the beans", 2)
    _, plan = document(a, "Beds", 3), board(a, "the plan", 4)
    (a.dir / "uploads").mkdir(exist_ok=True)
    (a.dir / "uploads" / "bed.bin").write_bytes(b"bed")
    a.session.add_all([
        EntryLink(source_entry_id=one.id, target_entry_id=two.id, reason="same day", created_at=_at(5)),
        Attachment(entry_id=one.id, filename="bed.png", stored_name="bed.bin", mime="image/png", size=3),
        Reminder(text="feed them", entry_id=two.id, due_at=_at(50), created_at=_at(5)),
        WhiteboardNode(board_id=plan.id, entry_id=one.id, comments=[{"id": "c", "text": "here", "replies": []}]),
        WhiteboardSketch(board_id=plan.id, data=json.dumps({"type": "text", "text": "gate", "points": [[0, 0]]}))])
    a.stamp(plan, 6)
    a.session.add(EntryBookmark(entry_id=one.id, bookmark_id=save(a, "seeds", 6).id))
    a.session.commit()


def again(b: Notebook, a: Notebook) -> None:
    """B reads A's notes from the first one, and knows of no sync before."""
    sync_state.save_peer(b.dir, a.device, cursor=0)


@pytest.fixture()
def stocked(pair):  # noqa: F811
    a, b, pull, links = pair
    filled(a)
    return a, b, pull, links[b.dir]


def _names(b: Notebook) -> set[str]:
    b.session.expire_all()
    return {manager.readable_content(e) for e in b.session.scalars(select(Entry))}


def test_a_spoiled_note_never_stops_the_ones_after_it(stocked, monkeypatch):
    a, b, pull, link = stocked
    first = sync_segments.export_segment(a.session, a.device, 0, b.device)["notes"][0]
    real = link.fetch
    ways = list(spoiled(first, 2))
    assert len(ways) > 250
    for start in range(0, len(ways), 40):  # many spoiled notes in one segment, each under a sid of its own
        def fetch(since: int, me: str, start: int = start) -> dict:
            segment = real(since, me)
            bad = []
            for n, spoil in enumerate(ways[start:start + 40]):
                item = {**copy.deepcopy(first), "sid": f"{a.device}:{9000 + start + n}"}
                spoil(item)
                bad.append(item)
            segment["notes"] = [*bad, "a word", None, *segment["notes"]] if since == 0 else segment["notes"]
            segment["digest"] = sync_segments.digest(segment["notes"])
            return segment

        monkeypatch.setattr(link, "fetch", fetch)
        again(b, a)
        assert pull(b)["error"] == sync_pull.LEFT_OUT
        assert {"prune the roses", "water the beans"} <= _names(b)
    monkeypatch.setattr(link, "fetch", real)
    assert pull(b)["error"] == ""


@pytest.mark.parametrize("kind", ["document", "board", "file"])
def test_a_spoiled_document_board_or_file_never_stops_a_sync(stocked, monkeypatch, kind):
    a, b, pull, link = stocked
    pull(b)
    [line] = [x for x in link.manifest(b.device)["items"] if x["kind"] == kind]
    [item] = link.items(kind, [line["sid"]], b.device)
    ways = list(spoiled(item, 2 if kind == "document" else 4))
    ways = ways[::max(1, len(ways) // 160)]
    manifest, items = link.manifest, link.items

    def many(me: str) -> dict:
        answer = manifest(me)
        answer["items"] += [{**line, "sid": f"{a.device}:{9000 + n}", "hash": f"h{n}"} for n in range(len(ways))]
        return {**answer, "digest": sync_extras.digest(answer["items"])}

    def bad(which: str, sids: list[str], me: str) -> list:
        found = items(which, [s for s in sids if int(s.split(":")[1]) < 9000], me)
        for sid in sids if which == kind else []:
            if (n := int(sid.split(":")[1]) - 9000) >= 0:
                one = {**copy.deepcopy(item), "sid": sid}
                ways[n](one)
                found.append(one)
        return found

    monkeypatch.setattr(link, "manifest", many)
    monkeypatch.setattr(link, "items", bad)
    note(a, "after it", 9)
    done = pull(b)
    assert done["error"] in SAID and done["error"] != sync_segments.DAMAGED
    assert "after it" in _names(b) and "Beds" in set(b.session.scalars(select(Document.title)))
    monkeypatch.undo()
    monkeypatch.setattr(sync_pull, "_transport", lambda: link)
    assert sync_pull.pull(b.session, b.dir)["error"] == ""


@pytest.mark.parametrize("part", ["items", "links", "spaces", "reminder", "bookmark"])
def test_a_spoiled_list_never_stops_a_sync_part_way(stocked, monkeypatch, part):
    a, b, pull, link = stocked
    pull(b)
    real = link.manifest
    whole = real(b.device)
    assert whole.get(part), sorted(whole)
    ways = list(spoiled(whole[part], 3 if part == "items" else 4))
    for spoil in ways[::max(1, len(ways) // 90)]:
        answer = copy.deepcopy(whole)
        try:
            spoil(answer[part])
        except (TypeError, KeyError, IndexError):
            continue
        _digested(answer, part)
        monkeypatch.setattr(link, "manifest", lambda me, answer=answer: copy.deepcopy(answer))
        done = pull(b)
        assert done["error"] in SAID, answer[part]
    monkeypatch.setattr(link, "manifest", real)
    assert pull(b)["error"] == ""


def _digested(answer: dict, part: str) -> None:
    """The digest a sender that means it would send with the spoiled part."""
    told = answer[part]
    if part == "items":
        answer["digest"] = sync_extras.digest(told)
    elif part in ("reminder", "bookmark"):
        told["digest"], told["more_digest"] = sync_segments.digest([told.get("rows"), told.get("gone")]), sync_segments.digest(told.get("more"))
    else:
        keys = ("links", "gone", "replies", "kinds") if part == "links" else ("items", "names")
        told["digest"] = sync_segments.digest([{k: told.get(k) for k in keys}])


@pytest.mark.parametrize("line", [{"sid": "abcdefabcdef:1", "had": [1]}, {"sid": 4, "had": []}, {"sid": "\u00b2:\u00b2", "had": []}, None])
def test_a_line_of_what_is_private_there_is_checked_before_it_is_read(line):
    """The reviewer's own: `had` was split as words while the rows were being written. Left out, counted and not taken
    for a deletion (L-general-5502): a line that names no row is an unknown one."""
    told = {"rows": [], "gone": [], "more": {"purged": [], "home": [line], "on": {}}, "format": sync_rows.FORMAT}
    told["digest"], told["more_digest"] = sync_segments.digest([[], []]), sync_segments.digest(told["more"])
    body = sync_rows._checked(told)  # noqa: SLF001
    named = line["sid"] if line and isinstance(line["sid"], str) else None
    assert body.home == [] and body.damaged == 1 and body.unknown == {named}


# --- a pull cut off part way ---------------------------------------------------------------------------------------


@pytest.mark.parametrize("cut", ["_write_board", "_seal_board", "save"])
def test_a_pull_cut_off_as_it_keeps_a_board_leaves_one_copy_not_two(pair, monkeypatch, cut):  # noqa: F811
    from tessellate.entry.sync_base import Base

    a, b, pull, _ = pair
    plan = board(a, "the plan", 1)
    apart = note(a, "only here", 1)
    a.session.add(WhiteboardNode(board_id=plan.id, entry_id=apart.id))
    a.stamp(plan, 1)
    pull(b)
    [mine] = [e for e in b.notes() if e.is_board]
    b.session.add(WhiteboardSketch(board_id=mine.id, data=json.dumps({"type": "text", "text": "mine"})))
    b.stamp(mine, 2)
    a.session.add(WhiteboardSketch(board_id=plan.id, data=json.dumps({"type": "text", "text": "theirs"})))
    a.stamp(plan, 3)
    owner = Base if cut == "save" else sync_extras_apply.Apply
    real, calls = getattr(owner, cut), []

    def stops(self, *args):  # noqa: ANN001, ANN002, ANN202
        calls.append(cut)
        if len(calls) == (2 if cut == "_write_board" else 1):  # the copy is written first
            raise MemoryError
        return real(self, *args)

    with monkeypatch.context() as broken:
        broken.setattr(owner, cut, stops)
        assert pull(b)["error"] == sync_pull.STOPPED
    done = pull(b)
    assert done["error"] == ""
    pull(b)
    assert sorted(e.content for e in b.notes() if e.is_board) == ["the plan", "the plan (before the other computer's version)"]
