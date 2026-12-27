"""Source text: the toast and the link need the running app, which a browser sweep drove.

L-general-10051: binning a note left its reminders open with nothing said. The toast reads this count."""

from pathlib import Path

NOTE_CARDS = (Path(__file__).resolve().parents[1] / "frontend" / "js" / "note-cards-late.js").read_text(encoding="utf-8")


def test_a_binned_notes_open_reminders_are_still_counted(client) -> None:
    note = client.post("/entries", json={"content": "Pay the plumber"}).json()
    client.post("/reminders", json={"text": "Pay", "due_at": "2030-01-01T09:00:00", "entry_id": note["id"]})
    client.delete(f"/entries/{note['id']}")
    assert client.get(f"/reminders/counts?ids={note['id']}").json()["counts"][str(note["id"])] == 1


def test_the_bin_toast_says_so() -> None:
    """Source text: the toast is drawn by the app's own scope."""
    assert "reminder stays set" in NOTE_CARDS and "reminders stay set" in NOTE_CARDS
