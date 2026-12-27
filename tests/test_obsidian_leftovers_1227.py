"""What a person moving a vault from Obsidian would expect of the leftovers: empty pages that exist stay, a page is named
by its file, the top of the vault stays unfiled, and a preview reads a link to a part, and a picture mid-sentence, as words."""

from __future__ import annotations

from tessellate.core.database import Entry
from tessellate.entry import manager_text

PNG = b"\x89PNG\r\n\x1a\n" + b"a beach" * 40

VAULT = {
    "v/Trips.md": b"Pack from [[Packing list#Clothes]] and ![[beach.png]].\nSee [[Ideas]].\n",
    "v/Packing list.md": b"## Clothes\n- hat\n",
    "v/Ideas.md": b"",
    "v/Untitled.md": b"",
    "v/Trips/Beach day.md": b"![[beach.png]]\n",
    "v/media/beach.png": PNG,
}


def _send(client, vault=VAULT, **query):
    parts = [("files", (name, data, "application/octet-stream")) for name, data in vault.items()]
    asked = "&".join(f"{k}={v}" for k, v in {"source": "obsidian", **query}.items())
    return client.post(f"/import/app?{asked}", files=parts)


def _notes(session) -> dict[str, Entry]:
    return {e.source_path.removeprefix("obsidian:v/"): e for e in session.query(Entry).filter(Entry.source_path.isnot(None))}


def test_an_empty_page_with_a_name_comes_in(client, session):
    answer = _send(client).json()
    notes = _notes(session)
    assert notes["Ideas.md"].content == "# Ideas"
    assert "Untitled.md" not in notes and any("Untitled.md: empty" in said for said in answer["skipped"])


def test_a_page_opening_with_a_section_heading_keeps_its_file_name(client, session):
    _send(client)
    assert _notes(session)["Packing list.md"].content == "# Packing list\n\n## Clothes\n- hat"


def test_the_top_of_a_vault_with_folders_is_left_unfiled(client, session):
    _send(client)
    top = _notes(session)["Trips.md"]
    assert top.filing_state != "pending"


def test_a_flat_vault_is_still_filed_by_its_words(client, session):
    _send(client, {"v/Trips.md": b"Flights to book.\n"})
    assert _notes(session)["Trips.md"].filing_state == "pending"


def test_the_preview_reads_a_part_link_and_a_picture_in_a_sentence(client):
    rows = {row["path"]: row for row in _send(client, dry_run=1).json()["notes"]}
    assert rows["v/Trips.md"]["snippet"].startswith("Pack from Packing list > Clothes and beach.")


def test_a_link_to_a_part_reads_as_note_then_part():
    assert manager_text.wiki_shown("Packing list#Clothes") == "Packing list > Clothes"
    assert manager_text.wiki_shown("Packing list#^a1") == "Packing list"
    assert manager_text.wiki_shown("C# notes") == "C# notes"
    assert manager_text.wiki_shown("Issue #12") == "Issue #12"
    assert manager_text.wiki_shown("A#B|shown") == "shown"
