"""Source text: the toast and the link need the running app, which a browser sweep drove.

L-general-10051: binning a note left its reminders open with nothing said. The toast reads this count. A binned
note's reminders are out of every list and ring until it is restored."""

from pathlib import Path

NOTE_CARDS = (Path(__file__).resolve().parents[1] / "frontend" / "js" / "note-cards-late.js").read_text(encoding="utf-8")


def test_a_binned_notes_open_reminders_are_still_counted(client) -> None:
    note = client.post("/entries", json={"content": "Pay the plumber"}).json()
    client.post("/reminders", json={"text": "Pay", "due_at": "2030-01-01T09:00:00", "entry_id": note["id"]})
    client.delete(f"/entries/{note['id']}")
    assert client.get(f"/reminders/counts?ids={note['id']}").json()["counts"][str(note["id"])] == 1


def test_the_bin_toast_says_so() -> None:
    """Source text: the toast is drawn by the app's own scope."""
    assert "reminder went with it" in NOTE_CARDS and "reminders went with it" in NOTE_CARDS


def test_a_binned_notes_reminder_is_not_listed_and_comes_back_with_it(client, session) -> None:
    from tessellate.ai import tools

    note = client.post("/entries", json={"content": "Pay the plumber"}).json()
    document = client.post("/documents", json={"title": "Lease", "content": "Words"}).json()
    client.post("/reminders", json={"text": "Zither", "due_at": "2030-01-01T09:00:00", "entry_id": note["id"]})
    client.post("/reminders", json={"text": "Quokka", "due_at": "2030-01-01T09:00:00", "document_id": document["id"]})
    client.delete(f"/entries/{note['id']}")
    client.delete(f"/documents/{document['id']}")

    def listed() -> str:
        session.expire_all()
        return client.get("/reminders").text + str(tools.execute_tool(session, "list_reminders", {"include_done": True}))

    assert "Zither" not in listed() and "Quokka" not in listed()
    gone = client.post(f"/entries/{note['id']}/restore")
    assert gone.status_code == 200, gone.text
    assert "Zither" in listed() and "Quokka" not in listed()
