"""Three faults a review found in the vault import and the bin's Restore all."""

import io
import threading
import zipfile

from tests._clock import SUITE_NOW, pin_clock

NOTES = {"vault/One.md": "first note\n", "vault/sub/Two.md": "---\ntags: [a]\n---\nsecond note\n"}
PICTURE = ("vault/attachments/p.png", b"\x89PNG\r\n\x1a\n" + b"0" * 32)


def _vault(client, **query):
    files = [("files", (name, text.encode())) for name, text in NOTES.items()] + [("files", PICTURE)]
    params = "".join(f"&{key}={value}" for key, value in query.items())
    return client.post(f"/import/app?source=obsidian{params}", files=files).json()


def _markdown(client, names=NOTES):
    return client.post("/import/markdown", files=[("files", (name, text.encode())) for name, text in names.items()])


def _count(client) -> int:
    return len(client.get("/entries").json())


def test_notes_markdown_import_brought_in_are_already_here_to_the_vault_reader(client) -> None:
    first = _markdown(client).json()
    assert first["imported"] == 2
    seen = _vault(client, dry_run=1)
    assert [row["already"] for row in seen["notes"]] == [True, True]
    said = _vault(client)
    assert (said["imported"], said["already"]) == (0, 2)
    assert _count(client) == 2


def test_an_edited_file_still_comes_in(client) -> None:
    _markdown(client, {"vault/One.md": "an older text\n"})
    said = _vault(client)
    assert said["imported"] == 2


def test_a_zipped_vault_knows_the_markdown_import_s_notes_too(client) -> None:
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as archive:
        for name, text in NOTES.items():
            archive.writestr(name, text)
    first = client.post("/import/markdown", files={"files": ("v.zip", out.getvalue())}).json()
    assert first["imported"] == 2
    said = client.post("/import/app?source=obsidian", files={"files": ("v.zip", out.getvalue())}).json()
    assert (said["imported"], said["already"]) == (0, 2)


def test_markdown_imports_take_the_one_write_turn(client) -> None:
    from tessellate.entry import importer

    done = threading.Event()
    with importer.WRITING:
        sent = threading.Thread(target=lambda: (_markdown(client), done.set()))
        sent.start()
        assert not done.wait(1.5), "it wrote while another import held the turn"
    sent.join(30)
    assert done.is_set() and _count(client) == 2


def _binned(client) -> int:
    return len(client.get("/bin").json()["rows"].get("note", []))


def test_restore_all_goes_past_the_page_the_library_lists_and_is_one_undo(client, session, monkeypatch) -> None:
    """The bin was listed 200 at a time and the press stopped there. It is one request now (`/bin/restore-all`)."""
    from tessellate.core.database import Entry, utcnow

    pin_clock(monkeypatch, SUITE_NOW)
    session.add_all(Entry(content=f"note {i}", is_deleted=True, deleted_at=utcnow()) for i in range(230))
    session.commit()
    back = client.post("/bin/restore-all").json()
    assert (back["count"], back["left"], _binned(client)) == (230, 0, 0)
    undone = client.post("/bin/fill", json=back["moved"]).json()
    assert undone["count"] == 230 and _binned(client) == 230
