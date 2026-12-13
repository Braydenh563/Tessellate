"""A list said from a note reads as its items, in plain words (the owner, 2026-12-13).

"Your test-checklist note lists two items: run the installer, then open the
file dialogue and pick a folder with 200 files and drag a PDF onto the
window; the import toast says it was filed." ran two items into one. Each
item is said by its own first clause, a bracketed aside left out, and items
that hold their own "and" or comma are parted by semicolons. The words stay
the person's. Fixed day.
"""

from __future__ import annotations

from datetime import date

from tessellate.ai import composer_digest

TODAY = date(2026, 10, 20)
CHECKLIST = """- Do this on a real Windows 10/11 PC, on the merged build (after hub-small, hub-o36, hub-finish-ui and O47-merge-wip are in).
- Run the installer, then open the file dialogue and pick a folder with 200 files.
- Check the launcher starts in under 3 seconds and the tray icon shows.
- Drag a PDF onto the window; the import toast says it was filed.
- Sleep the PC for ten minutes and wake it; the lock screen comes back."""


def _view(i: int, title: str, body: str) -> dict:
    stamp = f"2026-10-1{i}T09:00:00"
    return {"id": i, "source_id": i, "title": title, "content": f"# {title}\n\n{body}", "tags": [], "category": "Work", "created_at": stamp, "updated_at": stamp}


NOTES = [_view(1, "test-checklist", CHECKLIST), _view(2, "Tax files", "Keep receipts in the blue folder."), _view(3, "Photos", "Back up the photo files to the external drive monthly.")]


def _list_line() -> str:
    said = composer_digest.answer("files", NOTES, today=TODAY)["text"]
    line = next((p for p in said.split("\n\n") if "test-checklist note lists" in p), "")
    assert line, said
    return line


def test_each_item_is_its_own_clause_parted_by_semicolons():
    line = _list_line()
    assert "200 files; and drag a PDF onto the window" in line, line


def test_the_clause_after_a_semicolon_inside_an_item_is_left_out():
    assert "the import toast" not in _list_line()


def test_the_items_keep_the_persons_words():
    assert "open the file dialogue and pick a folder with 200 files" in _list_line()


def test_a_bracketed_aside_is_left_out_of_an_item():
    from tessellate.ai import composer_digest_gist

    said = composer_digest_gist._plain_item("Do this on the merged build (after hub-small and hub-o36 are in).")  # noqa: SLF001
    assert said == "Do this on the merged build", said


def test_a_note_that_is_a_list_is_said_by_its_first_items_not_quoted_whole():
    said = composer_digest.answer("my checklists", [NOTES[0]], today=TODAY)["text"]
    assert said.startswith("Your test-checklist note lists five items:"), said
    assert "and two more" in said and "**Also:**" not in said and "hub-o36" not in said, said
