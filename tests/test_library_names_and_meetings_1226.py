"""The Library, used with a few hundred notes: a card is called by its note's first line, and the Meetings chip
counts and lists every meeting, not those that happen to be among the newest 200 notes."""

import json
from datetime import datetime, timedelta

import pytest

from tessellate.api.library_clip import TITLE_CHARS, title_and_preview
from tessellate.core.database import Entry
from tessellate.repo import library as library_repo
from tests._app_js import JS_DIR


@pytest.mark.parametrize(
    ("text", "title", "preview"),
    [
        ("Catch-up with Lena about the refit\n\nWe agreed to call.", "Catch-up with Lena about the refit", "We agreed to call."),
        ("# Bread\n\nFlour.", "Bread", "Flour."),
        ("One line only", "One line only", "One line only"),
        ("- milk\n- eggs", "milk", None),
        ("> quoted\nmore", "quoted", None),
        ("$$\na^2\n$$\nwords", None, None),
        ("", "Empty note", ""),
        ("2026 was a good year\nWe moved.", "2026 was a good year", "We moved."),
        ("-5 degrees tonight\nBring the pots in.", "-5 degrees tonight", "Bring the pots in."),
    ],
)
def test_a_card_is_called_by_its_first_line(text, title, preview):
    got, source = title_and_preview(text)
    assert len(got) <= TITLE_CHARS or text.startswith("#")
    if title is not None:
        assert got.startswith(title)
    if preview is not None:
        assert source.strip() == preview


def test_a_long_first_line_is_clipped_not_split():
    text = "word " * 30 + "\nnext"
    got, source = title_and_preview(text)
    assert len(got) == TITLE_CHARS and source == text


def test_old_meetings_are_counted_and_listed(session, monkeypatch):
    from tessellate.api import routes_library

    monkeypatch.setattr(routes_library, "PER_KIND_LIMIT", 5)
    start = datetime(2026, 1, 1, 9, 0)
    for n in range(12):
        meeting = n < 4  # the oldest four
        session.add(
            Entry(content=f"Note {n}\n\nwords", tags=json.dumps(["meeting"] if meeting else ["x"]), created_at=start + timedelta(days=n))
        )
    session.add(Entry(content="gone", tags=json.dumps(["meeting"]), created_at=start, is_deleted=True))
    session.add(Entry(content="about a meeting", tags=json.dumps(["meetings"]), created_at=start))
    session.commit()
    body = routes_library.library(session=session, q="")
    notes = [i for i in body["items"] if i["kind"] == "note"]
    assert body["counts"]["meeting"] == library_repo.meeting_total(session, library_repo.totals(session)[-1], private=True) == 4
    assert sum("meeting" in i["tags"] for i in notes) == 4
    assert len({i["id"] for i in notes}) == len(notes)
    assert body["counts"]["note"] == 13


def test_a_meeting_is_not_added_twice_to_everything():
    text = (JS_DIR / "library-doc-types.js").read_text(encoding="utf-8")
    assert 'const out = ["meeting",' in text


def test_the_back_to_top_arrow_is_asked_again_on_a_library_page_change():
    text = (JS_DIR / "library-selectbars.js").read_text(encoding="utf-8")
    at = text.index('classList.toggle("hidden", id !== targetId)')
    assert "scrollTopUpdate?.()" in text[at : at + 200]


def test_a_private_meeting_counts_only_while_the_vault_is_open(session, unlocked_vault):
    for private in (False, True):
        session.add(Entry(content="# Stand-up", tags=json.dumps(["meeting"]), is_private=private))
    session.commit()
    assert [library_repo.meeting_total(session, library_repo.totals(session)[-1], private=p) for p in (False, True)] == [1, 2]
    assert [len(library_repo.meeting_notes(session, 9, private=p)) for p in (False, True)] == [1, 2]
