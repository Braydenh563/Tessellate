"""L-general-10051: binning a note left its reminders open with nothing said. The toast reads this count
(`test_reminders_stay_12201.py`)."""


def test_a_binned_notes_open_reminders_are_still_counted(client) -> None:
    note = client.post("/entries", json={"content": "Pay the plumber"}).json()
    client.post("/reminders", json={"text": "Pay", "due_at": "2030-01-01T09:00:00", "entry_id": note["id"]})
    client.delete(f"/entries/{note['id']}")
    assert client.get(f"/reminders/counts?ids={note['id']}").json()["counts"][str(note["id"])] == 1

