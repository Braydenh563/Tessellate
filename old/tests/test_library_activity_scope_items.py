"""A document's, reminder's or other item's Activity row follows its item's space (audit c3, 1222).

Measured before: "Created a document: Vortigaunt plan" and the reminder beside
it showed in every space's feed, because only a note's row was narrowed.
"""

from __future__ import annotations


def _titles(client, workspace: str) -> str:
    reply = client.get("/library", headers={"X-Workspace-ID": workspace})
    assert reply.status_code == 200
    return " | ".join(i["preview"] for i in reply.json()["items"] if i["kind"] == "activity")


def test_another_spaces_document_and_reminder_stay_out_of_activity(client):
    work = client.post("/spaces", json={"name": "Client work"}).json()["id"]
    home = client.post("/spaces", json={"name": "Home life"}).json()["id"]
    here = {"X-Workspace-ID": work}
    doc = client.post("/documents", json={"title": "Vortigaunt plan"}, headers=here)
    assert doc.status_code < 300, doc.text
    reminder = client.post(
        "/reminders", json={"text": "Vortigaunt follow-up", "due_at": "2030-01-02T09:00:00Z"}, headers=here
    )
    assert reminder.status_code < 300, reminder.text

    assert "Vortigaunt plan" in _titles(client, work)
    assert "Vortigaunt follow-up" in _titles(client, work)
    assert "Vortigaunt" not in _titles(client, home)

    # Binned, the row stays in its own space and still out of the other.
    binned = client.delete(f"/documents/{doc.json()['id']}", headers=here)
    assert binned.status_code < 300
    assert "Vortigaunt plan" in _titles(client, work)
    assert "Vortigaunt" not in _titles(client, home)
